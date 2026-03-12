from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.exc import SQLAlchemyError

from app.models.embedding_models import Embedding
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)


class RetrievalCRUD:
    
    async def similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        top_k: int = 5,
        similarity_threshold: float = 0.25,
        content_type: Optional[str] = None,
        priority_filter: Optional[str] = None,
        role_filter: Optional[str] = None,
        context_filter: Optional[List[str]] = None
    ) -> List[tuple[Embedding, float]]:
        """
        Perform similarity search using pgvector's native operators.
        Returns a list of tuples (Embedding, similarity_score).
        """
        try:
            distance_expr = Embedding.embedding.cosine_distance(query_embedding)
            
            query = select(
                Embedding,
                (1 - distance_expr).label('similarity')
            )
            
            # Apply filters
            filters = []
            
            if content_type:
                filters.append(Embedding.content_type == content_type)
            
            if priority_filter:
                filters.append(
                    or_(
                        Embedding.meta_data['priority'].astext == priority_filter,
                        Embedding.meta_data['priority'].astext.is_(None)
                    )
                )
            
            if role_filter:
                filters.append(
                    or_(
                        Embedding.meta_data['role'].astext == role_filter,
                        Embedding.meta_data['role'].astext.is_(None)
                    )
                )
            
            if context_filter:
                context_conditions = [
                    Embedding.meta_data['context'].astext.contains(ctx)
                    for ctx in context_filter
                ]
                filters.append(or_(*context_conditions))
            
            distance_threshold = 1 - similarity_threshold
            filters.append(distance_expr <= distance_threshold)
            
            if filters:
                query = query.where(and_(*filters))
            
            query = query.order_by(distance_expr).limit(top_k)
            
            result = await db.execute(query)
            rows = result.all()
            
            return [(row[0], float(row[1])) for row in rows]
            
        except SQLAlchemyError as e:
            logger.error(f"Database error during similarity search: {str(e)}")
            raise
    
    async def retrieve_similar_chunks(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        top_k: int = 10,
        similarity_threshold: float = 0.25
    ):
        """Retrieve similar chunks with standard structure for agent."""
        try:
            results = await self.similarity_search(
                db=db,
                query_embedding=query_embedding,
                top_k=top_k,
                similarity_threshold=similarity_threshold
            )
            
            # Convert to expected format
            formatted_results = []
            for embedding, similarity_score in results:
                result = type('obj', (object,), {
                    'chunk_id': embedding.id,
                    'content': embedding.content,
                    'metadata': embedding.meta_data or {},
                    'similarity_score': similarity_score,
                    'chunk_type': embedding.content_type or 'text'
                })
                formatted_results.append(result)
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error in retrieve_similar_chunks: {str(e)}")
            raise
    
    async def get_document_stats(self, db: AsyncSession) -> Optional[dict]:
        """Get statistics about embedded documents."""
        try:
            from sqlalchemy import func
            
            query = select(
                func.count(Embedding.id).label('total_embeddings'),
                func.count(func.distinct(Embedding.filename)).label('total_documents'),
                func.max(Embedding.uploaded_at).label('last_upload')
            )
            result = await db.execute(query)
            row = result.first()
            
            if row:
                return {
                    "total_embeddings": row[0],
                    "total_documents": row[1],
                    "last_upload": row[2]
                }
            return None
        except SQLAlchemyError as e:
            logger.error(f"Database error getting document stats: {str(e)}")
            raise


retrieval_crud = RetrievalCRUD()
