import asyncio
import io
import hashlib
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from PIL import Image
import pytesseract
import torch
from transformers import BlipProcessor, BlipForConditionalGeneration

from app.core.config import get_settings
from app.crud.retrieval_crud import retrieval_crud
from app.schemas import retrieval_schemas
from app.utils.logger_utils import get_logger
from langchain_huggingface import HuggingFaceEmbeddings

logger = get_logger(__name__)
settings = get_settings()


class RetrievalService:
    
    def __init__(self):
        """Initialize retrieval service with embeddings and image processing models."""
        self.model = settings.EMBEDDING_MODEL
        self.dimension = settings.EMBEDDING_DIMENSION
        
        self.hf_embeddings = HuggingFaceEmbeddings(
            model_name=self.model,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        self.device = "cpu"
        
        try:
            self.blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
            self.blip_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base").to(self.device)
        except Exception as e:
            logger.error(f"Failed to load BLIP model: {e}")
            self.blip_processor = None
            self.blip_model = None
        
        self.image_cache: Dict[str, str] = {}
    
    async def create_embedding(self, text: str) -> List[float]:
        """Create embedding vector for text query."""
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
    
    def _compute_image_hash(self, image_data: bytes) -> str:
        """Compute SHA-256 hash of image bytes for caching."""
        return hashlib.sha256(image_data).hexdigest()
    
    def _process_image_to_text(self, image_data: bytes, filename: str) -> str:
        """Process image and return text description. Uses cache if available."""
        try:
            image_hash = self._compute_image_hash(image_data)
            if image_hash in self.image_cache:
                logger.info(f"Using cached description for {filename} (hash: {image_hash[:16]}...)")
                return self.image_cache[image_hash]
            
            pil_image = Image.open(io.BytesIO(image_data))
            
            if pil_image.mode not in ('RGB', 'L'):
                pil_image = pil_image.convert('RGB')
            elif pil_image.mode == 'L':
                pil_image = pil_image.convert('RGB')
            
            caption = ""
            ocr_text = ""
            
            if self.blip_model and self.blip_processor:
                try:
                    inputs = self.blip_processor(pil_image, return_tensors="pt").to(self.device)
                    out = self.blip_model.generate(**inputs, max_length=50)
                    caption = self.blip_processor.decode(out[0], skip_special_tokens=True)
                    logger.info(f"BLIP caption for {filename}: {caption}")
                except Exception as e:
                    logger.warning(f"BLIP captioning failed for {filename}: {str(e)}")
            
            try:
                ocr_text = pytesseract.image_to_string(pil_image).strip()
                if ocr_text:
                    logger.info(f"OCR extracted {len(ocr_text)} characters from {filename}")
            except Exception as e:
                logger.warning(f"Tesseract OCR failed for {filename}: {str(e)}")
            
            description = f"Image: {filename}"
            if caption:
                description += f" - {caption}"
            if ocr_text:
                description += f" - Text: {ocr_text}"
            
            self.image_cache[image_hash] = description
            logger.info(f"Cached image description: {description} (hash: {image_hash[:16]}...)")
            
            return description
            
        except Exception as e:
            logger.error(f"Error processing image: {str(e)}")
            return f"Image: {filename}"
    
    async def retrieve_documents(
        self,
        db: AsyncSession,
        query: str,
        image_files: Optional[List[Dict[str, Any]]] = None,
        top_k: int = 5,
        similarity_threshold: float = 0.25,
        content_type: Optional[str] = None,
        priority_filter: Optional[str] = None,
        role_filter: Optional[str] = None,
        context_filter: Optional[List[str]] = None
    ) -> retrieval_schemas.RetrievalResponse:
        """Retrieve documents using semantic search with optional image processing."""
        try:
            combined_query = query
            
            if image_files:
                image_descriptions = []
                for img in image_files:
                    desc = self._process_image_to_text(img['content'], img['filename'])
                    image_descriptions.append(desc)
                
                combined_query = f"{query} {' '.join(image_descriptions)}" if query else ' '.join(image_descriptions)
            
            logger.info(f"Retrieving documents for: {combined_query[:100]}...")
            
            query_embedding = await self.create_embedding(combined_query)
            
            results_with_scores = await retrieval_crud.similarity_search(
                db=db,
                query_embedding=query_embedding,
                top_k=top_k * 2, 
                similarity_threshold=similarity_threshold,
                content_type=content_type,
                priority_filter=priority_filter,
                role_filter=role_filter,
                context_filter=context_filter
            )
            
            results = [
                {"embedding": embedding, "similarity": similarity}
                for embedding, similarity in results_with_scores
            ]
            
            if image_files:
                for item in results:
                    if item['embedding'].content_type == 'image':
                        boosted_score = min(1.0, item['similarity'] + settings.IMAGE_SCORE_BOOST)
                        logger.debug(f"Boosted image score: {item['similarity']:.4f} -> {boosted_score:.4f}")
                        item['similarity'] = boosted_score
            
            # Sort by priority first, then by similarity
            def sort_key(item):
                priority_order = {'life_threatening': 0, 'high': 1, 'general': 2}
                priority = item['embedding'].meta_data.get('priority', 'general') if item['embedding'].meta_data else 'general'
                priority_score = priority_order.get(priority, 3)
                return (priority_score, -item['similarity'])  # Negative similarity for descending order
            
            results.sort(key=sort_key)
            results = results[:top_k]
            
            retrieval_results = [
                retrieval_schemas.RetrievalResult(
                    filename=r["embedding"].filename,
                    page_number=r["embedding"].page_number,
                    chunk_index=r["embedding"].chunk_index,
                    content_type=r["embedding"].content_type,
                    content=r["embedding"].content,
                    similarity_score=round(r["similarity"], 4),
                    meta_data=r["embedding"].meta_data
                )
                for r in results
            ]
            
            await db.commit()
            
            logger.info(f"Retrieved {len(retrieval_results)} results")
            
            return retrieval_schemas.RetrievalResponse(
                query=combined_query,
                results=retrieval_results,
                total_results=len(retrieval_results),
                has_images=bool(image_files)
            )
        
        except Exception as e:
            logger.error(f"Error retrieving documents: {str(e)}", exc_info=True)
            raise


retrieval_service = RetrievalService()
