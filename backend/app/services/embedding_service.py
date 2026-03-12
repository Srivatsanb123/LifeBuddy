import asyncio
import io
import base64
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
import fitz
from PIL import Image
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from transformers import AutoTokenizer, BlipProcessor, BlipForConditionalGeneration
import pytesseract
import torch

from app.core.config import get_settings
from app.models.embedding_models import Embedding
from app.schemas import embedding_schemas
from app.crud.embedding_crud import embedding_crud
from app.utils.logger_utils import get_logger
from app.utils.exception_utils import BadRequestException
from app.utils.semantic_utils import SemanticChunker, TableNormalizer, ImageFilter


logger = get_logger(__name__)
settings = get_settings()


class EmbeddingService:
    
    def __init__(self):
        """Initialize embedding service with models and chunking utilities."""
        self.model = settings.EMBEDDING_MODEL
        self.dimension = settings.EMBEDDING_DIMENSION
        
        self.hf_embeddings = HuggingFaceEmbeddings(
            model_name=self.model,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model)
        except Exception as e:
            logger.warning(f"Could not load tokenizer for {self.model}: {e}. Falling back to character-based splitting.")
            self.tokenizer = None
        
        self.device = "cpu"
        
        try:
            self.blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
            self.blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base").to(self.device)
        except Exception as e:
            logger.error(f"Failed to load BLIP model: {e}")
            self.blip_processor = None
            self.blip_model = None
        
        def token_length(text: str) -> int:
            if self.tokenizer is None:
                return len(text)
            return len(self.tokenizer.encode(text, add_special_tokens=False))
        
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=token_length,
        )
        
        # Initialize semantic chunking utilities
        self.semantic_chunker = SemanticChunker(section_markers=settings.SECTION_MARKERS)
        self.table_normalizer = TableNormalizer()
        self.image_filter = ImageFilter(
            min_width=settings.MIN_IMAGE_WIDTH,
            min_height=settings.MIN_IMAGE_HEIGHT,
            min_ocr_length=settings.MIN_OCR_TEXT_LENGTH,
            require_content=settings.REQUIRE_IMAGE_CONTENT
        )
    
    async def create_embedding(self, text: str) -> List[float]:
        """Create embedding vector for text."""
        try:
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None, 
                self.hf_embeddings.embed_query,
                text
            )
            return embedding
        except Exception as e:
            logger.error(f"Error creating embedding: {str(e)}")
            raise
    
    async def create_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Create embedding vectors for multiple texts in batch."""
        try:
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None,
                self.hf_embeddings.embed_documents,
                texts
            )
            return embeddings
        except Exception as e:
            logger.error(f"Error creating batch embeddings: {str(e)}")
            raise
    
    def chunk_text(self, text: str, page_number: int = None) -> List[Dict[str, Any]]:
        """
        Chunk text using semantic chunking if enabled, otherwise use recursive splitter.
        """
        if settings.ENABLE_SEMANTIC_CHUNKING:
            return self.semantic_chunker.chunk_by_semantic_structure(text, page_number)
        else:
            chunks = []
            for chunk in [text]:
                text_chunks = self.recursive_splitter.split_text(chunk)
                for chunk_text in text_chunks:
                    chunks.append({
                        'content': chunk_text,
                        'section': 'general',
                        'role': 'general',
                        'priority': 'general',
                        'context': ['general']
                    })
            return chunks
    
    def _extract_text_from_page(self, page: fitz.Page) -> str:
        """Extract text content from PDF page."""
        text = page.get_text("text")
        return text.strip() if text else ""
    
    def _extract_tables_from_page(self, page: fitz.Page) -> List[Dict[str, Any]]:
        """Extract tables from PDF page."""
        tables = []
        try:
            tabs = page.find_tables()
            for idx, table in enumerate(tabs):
                table_data = table.extract()
                if table_data:
                    table_text = "\n".join([" | ".join([str(cell) for cell in row]) for row in table_data])
                    
                    normalized_rows = []
                    if settings.ENABLE_TABLE_NORMALIZATION:
                        normalized_rows = self.table_normalizer.normalize_table(table_data)
                    
                    tables.append({
                        "index": idx,
                        "bbox": table.bbox,
                        "content": table_text,
                        "normalized_rows": normalized_rows,
                        "rows": len(table_data),
                        "cols": len(table_data[0]) if table_data else 0
                    })
        except Exception as e:
            logger.warning(f"Error extracting tables: {str(e)}")
        return tables
    
    def _extract_images_from_page(self, page: fitz.Page, page_num: int) -> List[Dict[str, Any]]:
        """Extract images from PDF page with BLIP captions and OCR."""
        images = []
        try:
            image_list = page.get_images(full=True)
            for img_idx, img in enumerate(image_list):
                xref = img[0]
                base_image = page.parent.extract_image(xref)
                if base_image:
                    image_bytes = base_image["image"]
                    image_ext = base_image["ext"]
                    
                    try:
                        pil_image = Image.open(io.BytesIO(image_bytes))
                        
                        if pil_image.mode not in ('RGB', 'L'):
                            pil_image = pil_image.convert('RGB')
                        elif pil_image.mode == 'L':
                            pil_image = pil_image.convert('RGB')
                        
                        width, height = pil_image.size
                        
                        caption = ""
                        ocr_text = ""
                        
                        if self.blip_model and self.blip_processor:
                            try:
                                inputs = self.blip_processor(pil_image, return_tensors="pt").to(self.device)
                                out = self.blip_model.generate(**inputs, max_length=50)
                                caption = self.blip_processor.decode(out[0], skip_special_tokens=True)
                                logger.debug(f"BLIP caption for image {img_idx} on page {page_num}: {caption}")
                            except Exception as e:
                                logger.warning(f"BLIP captioning failed for image {img_idx}: {str(e)}")
                        
                        try:
                            ocr_text = pytesseract.image_to_string(pil_image).strip()
                            if ocr_text:
                                logger.debug(f"OCR extracted {len(ocr_text)} characters from image {img_idx} on page {page_num}")
                        except Exception as e:
                            logger.warning(f"Tesseract OCR failed for image {img_idx}: {str(e)}")
                        
                        should_embed, filter_reason = self.image_filter.should_embed_image(
                            width=width,
                            height=height,
                            caption=caption,
                            ocr_text=ocr_text
                        )
                        
                        if not should_embed:
                            logger.info(f"Skipping image {img_idx} on page {page_num}: {filter_reason}")
                            continue
                        
                        buffered = io.BytesIO()
                        pil_image.save(buffered, format="PNG")
                        img_str = base64.b64encode(buffered.getvalue()).decode()
                        
                        images.append({
                            "index": img_idx,
                            "width": width,
                            "height": height,
                            "format": image_ext,
                            "size": len(image_bytes),
                            "base64": img_str[:100],
                            "caption": caption,
                            "ocr_text": ocr_text,
                            "should_embed": should_embed,
                            "filter_reason": filter_reason
                        })
                    except Exception as e:
                        logger.warning(f"Error processing image {img_idx} on page {page_num}: {str(e)}")
        except Exception as e:
            logger.warning(f"Error extracting images from page {page_num}: {str(e)}")
        return images
    
    def _extract_pdf_content(self, file_path: str) -> Tuple[List[Dict[str, Any]], int]:
        """Extract all content from PDF including text, tables, and images."""
        pages_content = []
        
        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)
            
            for page_num in range(total_pages):
                page = doc[page_num]
                
                text = self._extract_text_from_page(page)
                tables = self._extract_tables_from_page(page)
                images = self._extract_images_from_page(page, page_num + 1)

                logger.info(f"Extracted page {page_num + 1}/{total_pages}: Text chars={len(text)}, Tables={len(tables)}, Images={len(images)}")
                
                pages_content.append({
                    "page_number": page_num + 1,
                    "text": text,
                    "tables": tables,
                    "images": images,
                    "has_text": bool(text),
                    "has_tables": bool(tables),
                    "has_images": bool(images)
                })
            
            doc.close()
            return pages_content, total_pages
        
        except Exception as e:
            logger.error(f"Error extracting PDF content: {str(e)}")
            raise
    
    async def _clear_all_embeddings(self, db: AsyncSession):
        """Clear all existing embeddings from database."""
        try:
            await embedding_crud.delete_all(db)
            await db.commit()
            logger.info("Cleared existing embeddings")
        except Exception as e:
            logger.error(f"Error clearing embeddings: {str(e)}")
            raise BadRequestException(f"Failed to clear embeddings: {str(e)}")
    
    async def _create_embedding_record(
        self,
        db: AsyncSession,
        filename: str,
        file_size: int,
        total_pages: int,
        page_number: Optional[int],
        chunk_index: int,
        content_type: str,
        content: str,
        embedding_vector: List[float],
        meta_data: Optional[Dict[str, Any]] = None
    ) -> Embedding:
        """Create and save embedding record to database."""
        try:
            return await embedding_crud.create(
                db=db,
                filename=filename,
                file_size=file_size,
                total_pages=total_pages,
                page_number=page_number,
                chunk_index=chunk_index,
                content_type=content_type,
                content=content,
                embedding_vector=embedding_vector,
                meta_data=meta_data
            )
        
        except Exception as e:
            logger.error(f"Error creating embedding record: {str(e)}")
            raise BadRequestException(f"Failed to create embedding: {str(e)}")
    
    async def process_pdf_file(
        self, 
        db: AsyncSession, 
        file_path: str,
        filename: str,
        file_size: int
    ) -> embedding_schemas.UploadResponse:
        """Process PDF file and create embeddings for all content."""
        try:
            logger.info(f"Starting PDF processing: {filename}")
            
            await self._clear_all_embeddings(db)
            
            pages_content, total_pages = self._extract_pdf_content(file_path)
            
            total_embeddings = 0
            chunk_index = 0
            
            for page_data in pages_content:
                page_num = page_data["page_number"]
                logger.info(f"Processing page {page_num}/{total_pages} - Text: {page_data['has_text']}, Tables: {len(page_data.get('tables', []))}, Images: {len(page_data.get('images', []))}")
                
                if page_data["has_text"] and page_data["text"]:
                    text_content = f"Page {page_num} - Text Content:\n{page_data['text']}"
                    chunks = self.chunk_text(text_content, page_num)
                    
                    if chunks:
                        chunk_texts = [chunk['content'] for chunk in chunks]
                        embeddings = await self.create_embeddings_batch(chunk_texts)
                        
                        for chunk_data, embedding in zip(chunks, embeddings):
                            enriched_metadata = {
                                "page": page_num,
                                "total_pages": total_pages,
                                "section": chunk_data.get('section', 'general'),
                                "role": chunk_data.get('role', 'general'),
                                "priority": chunk_data.get('priority', 'general'),
                                "context": chunk_data.get('context', ['general'])
                            }
                            
                            await self._create_embedding_record(
                                db=db,
                                filename=filename,
                                file_size=file_size,
                                total_pages=total_pages,
                                page_number=page_num,
                                chunk_index=chunk_index,
                                content_type="text",
                                content=chunk_data['content'],
                                embedding_vector=embedding,
                                meta_data=enriched_metadata
                            )
                            chunk_index += 1
                            total_embeddings += 1
                
                logger.info(f"Page {page_num}/{total_pages} completed - Total embeddings: {total_embeddings}")
                
                if page_data["has_tables"]:
                    for table in page_data["tables"]:
                        
                        if settings.ENABLE_TABLE_NORMALIZATION and table.get('normalized_rows'):
                            table_contents = table['normalized_rows']
                        else:
                            table_contents = [table['content']]
                        
                        for row_content in table_contents:
                            chunks = self.chunk_text(
                                f"Page {page_num} - Table {table['index'] + 1}:\n{row_content}",
                                page_num
                            )
                            
                            if chunks:
                                chunk_texts = [chunk['content'] for chunk in chunks]
                                embeddings = await self.create_embeddings_batch(chunk_texts)
                                
                                for chunk_data, embedding in zip(chunks, embeddings):
                                    enriched_metadata = {
                                        "page": page_num,
                                        "table_index": table['index'],
                                        "table_rows": table['rows'],
                                        "table_cols": table['cols'],
                                        "section": chunk_data.get('section', 'table'),
                                        "role": chunk_data.get('role', 'general'),
                                        "priority": chunk_data.get('priority', 'general'),
                                        "context": chunk_data.get('context', ['general'])
                                    }
                                    
                                    await self._create_embedding_record(
                                        db=db,
                                        filename=filename,
                                        file_size=file_size,
                                        total_pages=total_pages,
                                        page_number=page_num,
                                        chunk_index=chunk_index,
                                        content_type="table",
                                        content=chunk_data['content'],
                                        embedding_vector=embedding,
                                        meta_data=enriched_metadata
                                    )
                                    chunk_index += 1
                                    total_embeddings += 1
                
                if page_data["has_images"]:
                    for image in page_data["images"]:
                        if not image.get('should_embed', True):
                            continue
                        
                        caption = image.get('caption', '')
                        ocr_text = image.get('ocr_text', '')
                        
                        image_description = f"Page {page_num} - Image {image['index'] + 1}"
                        if caption:
                            image_description += f" - Caption: {caption}"
                        if ocr_text:
                            image_description += f" - Text: {ocr_text}"
                        
                        image_content = f"{image_description} [{image['width']}x{image['height']}, {image['format']}]"
                        
                        embedding = await self.create_embedding(image_content)
                        
                        chunks = self.chunk_text(image_content, page_num)
                        image_metadata = chunks[0] if chunks else {
                            'section': 'visual',
                            'role': 'image',
                            'priority': 'general',
                            'context': ['visual']
                        }
                        
                        enriched_metadata = {
                            "page": page_num,
                            "image_index": image['index'],
                            "width": image['width'],
                            "height": image['height'],
                            "format": image['format'],
                            "caption": caption,
                            "ocr_text": ocr_text,
                            "size": image['size'],
                            "section": image_metadata.get('section', 'visual'),
                            "role": image_metadata.get('role', 'image'),
                            "priority": image_metadata.get('priority', 'general'),
                            "context": image_metadata.get('context', ['visual'])
                        }
                        
                        await self._create_embedding_record(
                            db=db,
                            filename=filename,
                            file_size=file_size,
                            total_pages=total_pages,
                            page_number=page_num,
                            chunk_index=chunk_index,
                            content_type="image",
                            content=image_content,
                            embedding_vector=embedding,
                            meta_data=enriched_metadata
                        )
                        chunk_index += 1
                        total_embeddings += 1
            
            await embedding_crud.update_status(db=db, status="completed")
            
            await db.commit()
            
            logger.info(f"Successfully processed PDF {filename}: {total_embeddings} embeddings created")
            
            return embedding_schemas.UploadResponse(
                filename=filename,
                status="completed",
                total_embeddings=total_embeddings,
                total_pages=total_pages,
                message=f"Successfully processed {total_pages} pages with {total_embeddings} embeddings"
            )
        
        except BadRequestException:
            raise
        except Exception as e:
            await db.rollback()
            logger.error(f"Error processing PDF file: {str(e)}", exc_info=True)
            raise BadRequestException(f"Failed to process PDF: {str(e)}")
    
    async def delete_all_embeddings(self, db: AsyncSession):
        """Delete all embeddings from database."""
        try:
            count = await embedding_crud.delete_all(db)
            await db.commit()
            logger.info(f"Deleted {count} embeddings")
        except Exception as e:
            await db.rollback()
            logger.error(f"Error deleting embeddings: {str(e)}")
            raise


embedding_service = EmbeddingService()
