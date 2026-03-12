from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session_sql import get_db
from app.services.retrieval_service import retrieval_service
from app.schemas import retrieval_schemas
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/retrieval", tags=["Retrieval"])


@router.post("/search", response_model=retrieval_schemas.RetrievalResponse)
async def retrieve_documents(
    query: str = Form(...),
    images: Optional[List[UploadFile]] = File(None),
    top_k: int = Form(5),
    similarity_threshold: float = Form(0.25),
    content_type: Optional[str] = Form(None),
    priority_filter: Optional[str] = Form(None),
    role_filter: Optional[str] = Form(None),
    context_filter: Optional[str] = Form(None),  # Comma-separated string
    db: AsyncSession = Depends(get_db)
):
    from app.core.config import get_settings
    settings = get_settings()
    max_image_size = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    
    try:
        if not query or not query.strip():
            if not images:
                raise HTTPException(status_code=400, detail="Query text or images must be provided")
        
        context_list = None
        if context_filter:
            context_list = [ctx.strip() for ctx in context_filter.split(',') if ctx.strip()]
        
        image_files = None
        if images:
            image_files = []
            for img in images:
                if not img.filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')):
                    raise HTTPException(status_code=400, detail=f"Invalid image format: {img.filename}")
                
                image_contents = bytearray()
                while chunk := await img.read(256 * 1024):
                    if len(image_contents) + len(chunk) > max_image_size:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Image too large: {img.filename}. Maximum size: {settings.MAX_IMAGE_SIZE_MB}MB"
                        )
                    image_contents.extend(chunk)
                
                if len(image_contents) == 0:
                    raise HTTPException(status_code=400, detail=f"Empty image file: {img.filename}")
                
                image_files.append({
                    "filename": img.filename,
                    "content": bytes(image_contents),
                    "size": len(image_contents)
                })
            
            logger.info(f"Processing retrieval with {len(image_files)} images")
        
        results = await retrieval_service.retrieve_documents(
            db=db,
            query=query,
            image_files=image_files,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            content_type=content_type,
            priority_filter=priority_filter,
            role_filter=role_filter,
            context_filter=context_list
        )
        
        return results
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in retrieval: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")


@router.post("/search-text", response_model=retrieval_schemas.RetrievalResponse)
async def retrieve_by_text(
    request: retrieval_schemas.RetrievalRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        if not request.query or not request.query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")
        
        results = await retrieval_service.retrieve_documents(
            db=db,
            query=request.query,
            image_files=None,
            top_k=request.top_k,
            similarity_threshold=request.similarity_threshold,
            content_type=request.content_type,
            priority_filter=request.priority_filter,
            role_filter=request.role_filter,
            context_filter=request.context_filter
        )
        
        return results
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in text retrieval: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")
