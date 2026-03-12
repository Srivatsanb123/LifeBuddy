from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RetrievalRequest(BaseModel):
    """Request schema for document retrieval."""
    query: str
    top_k: int = Field(default=5, ge=1, le=50)
    similarity_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    content_type: Optional[str] = None
    priority_filter: Optional[str] = Field(
        default=None,
        description="Filter by priority: 'life_threatening', 'high', or 'general'"
    )
    role_filter: Optional[str] = Field(
        default=None,
        description="Filter by role: 'safety_rule', 'action', 'education', 'definition', or 'general'"
    )
    context_filter: Optional[List[str]] = Field(
        default=None,
        description="Filter by context tags like 'urban', 'disaster', 'fire', 'trauma', etc."
    )


class RetrievalResult(BaseModel):
    """Individual retrieval result schema."""
    filename: str
    page_number: Optional[int]
    chunk_index: int
    content_type: str
    content: str
    similarity_score: float
    meta_data: Optional[Dict[str, Any]] = None


class RetrievalResponse(BaseModel):
    """Response schema for document retrieval."""
    query: str
    results: List[RetrievalResult]
    total_results: int
    has_images: bool = False
