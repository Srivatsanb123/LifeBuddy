from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, update
from sqlalchemy.exc import SQLAlchemyError

from app.models.embedding_models import Embedding
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)


class EmbeddingCRUD:
    
    async def create(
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
        meta_data: Optional[dict] = None
    ) -> Embedding:
        """Create new embedding record in database."""
        try:
            embedding = Embedding(
                filename=filename,
                file_size=file_size,
                total_pages=total_pages,
                page_number=page_number,
                chunk_index=chunk_index,
                content_type=content_type,
                content=content,
                embedding=embedding_vector,
                meta_data=meta_data,
                status="processing"
            )
            
            db.add(embedding)
            await db.flush()
            
            return embedding
        except SQLAlchemyError as e:
            logger.error(f"Database error creating embedding: {str(e)}")
            raise
    
    async def update_status(
        self,
        db: AsyncSession,
        status: str
    ):
        """Update status of all embeddings."""
        try:
            await db.execute(
                update(Embedding).values(status=status)
            )
        except SQLAlchemyError as e:
            logger.error(f"Database error updating status: {str(e)}")
            raise
    
    async def delete_all(self, db: AsyncSession) -> int:
        """Delete all embeddings from database."""
        try:
            result = await db.execute(delete(Embedding))
            return result.rowcount
        except SQLAlchemyError as e:
            logger.error(f"Database error deleting all embeddings: {str(e)}")
            raise
    

embedding_crud = EmbeddingCRUD()
