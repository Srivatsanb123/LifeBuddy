import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session_sql import get_db
from app.services.embedding_service import embedding_service
from app.schemas import embedding_schemas
from app.utils.logger_utils import get_logger
from app.utils.exception_utils import BadRequestException

logger = get_logger(__name__)

router = APIRouter(prefix="/embeddings", tags=["Embeddings"])


@router.post("/upload", response_model=embedding_schemas.UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    from app.core.config import get_settings
    settings = get_settings()
    max_size_bytes = settings.MAX_PDF_SIZE_MB * 1024 * 1024
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    temp_file = None
    try:
        file_size = 0
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        
        while chunk := await file.read(512 * 1024): 
            file_size += len(chunk)
            if file_size > max_size_bytes:
                temp_file.close()
                Path(temp_file.name).unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File too large. Maximum size: {settings.MAX_PDF_SIZE_MB}MB"
                )
            temp_file.write(chunk)
        
        temp_file.close()
        
        if file_size == 0:
            raise HTTPException(status_code=400, detail="Empty file provided")
        
        logger.info(f"Processing document: {file.filename} ({file_size} bytes)")
        
        result = await embedding_service.process_pdf_file(
            db=db,
            file_path=temp_file.name,
            filename=file.filename,
            file_size=file_size
        )
        
        return result
    
    except BadRequestException as e:
        raise HTTPException(status_code=400, detail=str(e.detail))
    except Exception as e:
        logger.error(f"Error processing document: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing document: {str(e)}")
    finally:
        if temp_file and Path(temp_file.name).exists():
            try:
                Path(temp_file.name).unlink()
            except Exception as e:
                logger.warning(f"Failed to delete temporary file: {e}")


@router.delete("/")
async def delete_all_embeddings(
    db: AsyncSession = Depends(get_db)
):
    try:
        await embedding_service.delete_all_embeddings(db)
        return {"message": "All embeddings deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting embeddings: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting embeddings: {str(e)}")
