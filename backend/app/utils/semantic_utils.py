import re
from typing import List, Dict, Any, Tuple, Optional
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)


class SemanticChunker:
    """
    Splits text into semantically meaningful chunks based on document structure.
    Focuses on first-aid guideline patterns like headings, bullet blocks, and key sections.
    """
    
    def __init__(self, section_markers: List[str]):
        self.section_markers = [marker.lower() for marker in section_markers]
        self.heading_pattern = re.compile(
            r'^(#{1,6}\s+.+|[A-Z][^.!?]*:|\d+\.\s+[A-Z].+|[A-Z\s]{5,}(?:\n|$))',
            re.MULTILINE
        )
        self.bullet_pattern = re.compile(r'^[\s]*[•\-\*]\s+', re.MULTILINE)
        self.numbered_list_pattern = re.compile(r'^[\s]*\d+[\.)]\s+', re.MULTILINE)
    
    def chunk_by_semantic_structure(self, text: str, page_number: int = None) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []
        
        chunks = []
        paragraphs = re.split(r'\n\s*\n', text)
        
        current_section = None
        current_heading = None
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            is_heading = bool(self.heading_pattern.match(para))
            
            if is_heading:
                current_heading = para
                current_section = self._extract_section_name(para)
                
                if len(para) > 10:
                    chunks.append({
                        'content': para,
                        'section': current_section,
                        'role': 'heading',
                        'priority': self._classify_priority(para),
                        'context': self._extract_context(para)
                    })
            
            elif self.bullet_pattern.search(para) or self.numbered_list_pattern.search(para):
                bullet_items = self._split_bullet_list(para)
                for item in bullet_items:
                    if len(item.strip()) > 15:
                        chunks.append({
                            'content': item,
                            'section': current_section or 'general',
                            'role': self._classify_role(item),
                            'priority': self._classify_priority(item),
                            'context': self._extract_context(item)
                        })
            
            else:
                role = self._classify_role(para)
                
                if len(para) > 800:
                    sentences = self._split_into_sentences(para)
                    for sentence_group in self._group_sentences(sentences, max_length=600):
                        chunks.append({
                            'content': sentence_group,
                            'section': current_section or 'general',
                            'role': role,
                            'priority': self._classify_priority(sentence_group),
                            'context': self._extract_context(sentence_group)
                        })
                else:
                    chunks.append({
                        'content': para,
                        'section': current_section or 'general',
                        'role': role,
                        'priority': self._classify_priority(para),
                        'context': self._extract_context(para)
                    })
        
        logger.info(f"Created {len(chunks)} semantic chunks from text")
        return chunks
    
    def _extract_section_name(self, text: str) -> str:
        text = re.sub(r'^#{1,6}\s+', '', text)
        text = re.sub(r':\s*$', '', text)
        text = text.strip().lower()
        
        for marker in self.section_markers:
            if marker in text:
                return marker
        
        return text[:50]
    
    def _classify_role(self, text: str) -> str:
        text_lower = text.lower()
        
        if any(word in text_lower for word in ['danger', 'warning', 'caution', 'do not', 'never', 'always', 'must', 'critical']):
            return 'safety_rule'
        
        if any(word in text_lower for word in ['step', 'first', 'then', 'next', 'follow', 'apply', 'perform', 'check']):
            return 'action'
        
        if any(marker in text_lower for marker in ['education considerations', 'good practice', 'note', 'remember']):
            return 'education'
        
        if any(word in text_lower for word in ['is defined as', 'refers to', 'means', 'definition']):
            return 'definition'
        
        if 'key action' in text_lower:
            return 'action'
        
        return 'general'
    
    def _classify_priority(self, text: str) -> str:
        text_lower = text.lower()
        
        life_threatening_terms = [
            'cardiac arrest', 'choking', 'severe bleeding', 'unconscious',
            'not breathing', 'anaphylaxis', 'severe burn', 'spinal injury',
            'head injury', 'stroke', 'heart attack', 'emergency'
        ]
        
        if any(term in text_lower for term in life_threatening_terms):
            return 'life_threatening'
        
        high_priority_terms = [
            'warning', 'danger', 'caution', 'important', 'critical',
            'immediate', 'urgent', 'serious'
        ]
        
        if any(term in text_lower for term in high_priority_terms):
            return 'high'
        
        return 'general'
    
    def _extract_context(self, text: str) -> List[str]:
        text_lower = text.lower()
        contexts = []
        
        context_keywords = {
            'urban': ['city', 'urban', 'street', 'building'],
            'rural': ['rural', 'countryside', 'village', 'remote'],
            'disaster': ['disaster', 'emergency', 'crisis', 'catastrophe'],
            'wilderness': ['wilderness', 'hiking', 'outdoor', 'camping'],
            'home': ['home', 'household', 'domestic'],
            'workplace': ['workplace', 'work', 'office', 'industrial'],
            'water': ['water', 'drowning', 'swimming', 'aquatic'],
            'fire': ['fire', 'burn', 'flame', 'heat'],
            'trauma': ['trauma', 'injury', 'wound', 'fracture'],
            'medical': ['medical', 'illness', 'disease', 'condition']
        }
        
        for context, keywords in context_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                contexts.append(context)
        
        return contexts if contexts else ['general']
    
    def _split_bullet_list(self, text: str) -> List[str]:
        items = re.split(r'\n[\s]*[•\-\*]\s+|\n[\s]*\d+[\.)]]\s+', text)
        return [item.strip() for item in items if item.strip()]
    
    def _split_into_sentences(self, text: str) -> List[str]:
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _group_sentences(self, sentences: List[str], max_length: int = 600) -> List[str]:
        groups = []
        current_group = []
        current_length = 0
        
        for sentence in sentences:
            sentence_length = len(sentence)
            
            if current_length + sentence_length > max_length and current_group:
                groups.append(' '.join(current_group))
                current_group = [sentence]
                current_length = sentence_length
            else:
                current_group.append(sentence)
                current_length += sentence_length
        
        if current_group:
            groups.append(' '.join(current_group))
        
        return groups


class TableNormalizer:
    """
    Normalize table data into row-wise natural language sentences.
    """
    
    @staticmethod
    def normalize_table(table_data: List[List[str]], headers: Optional[List[str]] = None) -> List[str]:
        if not table_data or len(table_data) == 0:
            return []
        
        if headers is None:
            headers = [str(cell).strip() for cell in table_data[0]]
            data_rows = table_data[1:]
        else:
            data_rows = table_data
        
        sentences = []
        
        for row_idx, row in enumerate(data_rows):
            if not any(str(cell).strip() for cell in row):
                continue
            
            parts = []
            for col_idx, cell in enumerate(row):
                cell_text = str(cell).strip()
                if cell_text and col_idx < len(headers):
                    header = headers[col_idx].strip().lower()
                    header = re.sub(r'[:\s]*$', '', header)
                    
                    if header and cell_text:
                        parts.append(f"{header}: {cell_text}")
            
            if parts:
                sentence = "; ".join(parts) + "."
                sentences.append(sentence)
        
        logger.debug(f"Normalized table with {len(data_rows)} rows into {len(sentences)} sentences")
        return sentences


class ImageFilter:
    """
    Intelligent image filtering to skip non-informative images.
    """
    
    def __init__(
        self,
        min_width: int = 50,
        min_height: int = 50,
        min_ocr_length: int = 10,
        require_content: bool = True
    ):
        self.min_width = min_width
        self.min_height = min_height
        self.min_ocr_length = min_ocr_length
        self.require_content = require_content
    
    def should_embed_image(
        self,
        width: int,
        height: int,
        caption: str,
        ocr_text: str
    ) -> Tuple[bool, str]:
        if width < self.min_width or height < self.min_height:
            return False, f"Image too small: {width}x{height}"
        
        has_caption = caption and len(caption.strip()) > 5
        has_ocr = ocr_text and len(ocr_text.strip()) >= self.min_ocr_length
        
        if has_caption or has_ocr:
            content_sources = []
            if has_caption:
                content_sources.append("BLIP caption")
            if has_ocr:
                content_sources.append("OCR text")
            return True, f"Image has {' and '.join(content_sources)}"
        
        if self.require_content:
            return False, "No caption or OCR text extracted"
        
        return True, "Image processed"
