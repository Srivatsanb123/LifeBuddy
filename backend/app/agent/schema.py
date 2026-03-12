from typing import List, Dict, Any, Optional, AsyncGenerator
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from datetime import datetime


class ImageData(BaseModel):
    """Image data for processing."""
    image_bytes: bytes
    filename: str
    mime_type: Optional[str] = None


class RetrievalResult(BaseModel):
    """Result from retrieval node."""
    chunk_id: int
    content: str
    metadata: Dict[str, Any]
    similarity_score: float
    chunk_type: str


class RerankResult(BaseModel):
    """Result from rerank node."""
    chunk_id: int
    content: str
    metadata: Dict[str, Any]
    relevance_score: float
    rank_position: int
    reasoning: Optional[str] = None


class AgentState(TypedDict, total=False):
    """State for the LifeBuddy agent graph."""
    # Input
    query: str
    images: Optional[List[ImageData]]
    is_voice: bool
    session_id: str
        
    # Image to Text
    image_descriptions: Optional[List[str]]
    processed_query: str
    
    # Embedding
    query_embedding: Optional[List[float]]
    
    # Retrieval
    retrieval_results: Optional[List[RetrievalResult]]
    
    # Reranking
    reranked_results: Optional[List[RerankResult]]
    top_contexts: Optional[List[str]]
    
    # Answer Generation
    generated_answer: Optional[str]
    answer_metadata: Optional[Dict[str, Any]]
    
    # Validation & Response
    final_response: Optional[str]
    summarized_response: Optional[str]
    
    # Metadata
    metadata: Dict[str, Any]
    error: Optional[str]
    timestamp: datetime
