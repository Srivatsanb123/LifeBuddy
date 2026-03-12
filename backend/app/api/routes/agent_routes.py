import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, AsyncGenerator, Optional
from fastapi import APIRouter, HTTPException, File, UploadFile, Form
import io

from app.agent.agent import graph
from app.agent.schema import AgentState, ImageData
from app.agent.streaming import create_sse_stream
from app.utils.logger_utils import get_logger
from app.core.config import get_settings
from groq import Groq

logger = get_logger(__name__)
router = APIRouter(prefix="/agent", tags=["agent"])
settings = get_settings()

SUPPORTED_IMAGE_FORMATS = {"image/jpeg", "image/png", "image/webp", "image/gif"}
SUPPORTED_AUDIO_FORMATS = {"audio/mpeg", "audio/wav", "audio/ogg", "audio/flac", "audio/mp4", "audio/m4a", "audio/x-m4a"}


def _serialize_value(value: Any) -> Any:
    """Recursively serialize values to JSON-compatible format."""
    if value is None:
        return None
    elif isinstance(value, datetime):
        return value.isoformat()
    elif hasattr(value, "model_dump"):
        return _serialize_value(value.model_dump())
    elif hasattr(value, "dict"):
        return _serialize_value(value.dict())
    elif isinstance(value, dict):
        return {k: _serialize_value(v) for k, v in value.items()}
    elif isinstance(value, (list, tuple)):
        return [_serialize_value(item) for item in value]
    elif isinstance(value, (str, int, float, bool)):
        return value
    elif isinstance(value, bytes):
        return f"<bytes: {len(value)} bytes>"
    else:
        return str(value)


async def _validate_image_file(image_file: UploadFile) -> None:
    """Validate image file format and size."""
    
    if image_file.content_type not in SUPPORTED_IMAGE_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image format: {image_file.content_type}. Supported: {', '.join(SUPPORTED_IMAGE_FORMATS)}"
        )
    
    image_bytes = await image_file.read()
    file_size_mb = len(image_bytes) / (1024 * 1024)
    max_size_mb = settings.MAX_IMAGE_SIZE_MB
    
    if file_size_mb > max_size_mb:
        raise HTTPException(
            status_code=413,
            detail=f"Image file too large: {file_size_mb:.2f}MB exceeds limit of {max_size_mb}MB"
        )
    
    await image_file.seek(0)
    logger.info(f"Image validated: {image_file.filename} ({file_size_mb:.2f}MB)")


async def _validate_audio_file(audio_file: UploadFile) -> None:
    """Validate audio file format and size."""
    
    if audio_file.content_type not in SUPPORTED_AUDIO_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format: {audio_file.content_type}. Supported: {', '.join(SUPPORTED_AUDIO_FORMATS)}"
        )
    
    audio_bytes = await audio_file.read()
    file_size_mb = len(audio_bytes) / (1024 * 1024)
    max_size_mb = settings.MAX_AUDIO_SIZE_MB
    
    if file_size_mb > max_size_mb:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file too large: {file_size_mb:.2f}MB exceeds limit of {max_size_mb}MB"
        )
    
    await audio_file.seek(0)
    logger.info(f"Audio validated: {audio_file.filename} ({file_size_mb:.2f}MB)")


async def _transcribe_audio(audio_file: UploadFile) -> str:
    """Transcribe audio file to text using Groq Whisper API."""
    try:
        audio_bytes = await audio_file.read()
        client = Groq(api_key=settings.GROQ_API_KEY)
        transcript = client.audio.translations.create(
            file=(audio_file.filename, io.BytesIO(audio_bytes), audio_file.content_type),
            model="whisper-large-v3"
        )
        logger.info(f"Transcribed audio: {transcript.text}")
        return transcript.text
        
    except Exception as e:
        logger.error(f"Error transcribing audio: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Audio transcription failed: {str(e)}")


async def _stream_graph(
    query: str,
    images: Optional[List[ImageData]] = None,
    # is_voice added
    is_voice: bool = False,
    session_id: Optional[str] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """Stream graph execution events including node transitions and LLM tokens."""
    try:
        if not session_id:
            session_id = str(uuid.uuid4())

        initial_state: AgentState = {
            "query": query,
            "images": images,
            "is_voice": is_voice,
            "session_id": session_id,
            "metadata": {},
            "timestamp": datetime.now(timezone.utc)
        }

        config = {"configurable": {"thread_id": session_id}}
        final_state = None
        current_node = None

        async for event in graph.astream_events(initial_state, config=config):
            event_type = event.get("event")
            
            if event_type == "on_chain_start":
                node_name = event.get("name")
                if node_name and node_name not in ["LangGraph", "__start__"]:
                    current_node = node_name
                    yield {
                        "type": "node_start",
                        "node": node_name
                    }
            
            elif event_type == "on_chain_end":
                node_name = event.get("name")
                if node_name and node_name not in ["LangGraph", "__start__"]:
                    yield {
                        "type": "node_complete",
                        "node": node_name,
                        "status": "completed"
                    }
                elif node_name == "LangGraph":
                    final_state = event.get("data", {}).get("output", {})
            
            elif event_type == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    yield {
                        "type": "token",
                        "node": current_node or "unknown",
                        "token": chunk.content
                    }

        if final_state:
            yield {
                "type": "complete",
                "thread_id": session_id,
                "response": {
                    "final_response": final_state.get(
                        "final_response",
                        final_state.get("generated_answer", "No answer generated")
                    ),
                    "summarized_response": final_state.get(
                        "summarized_response",
                        final_state.get("generated_answer", "No answer generated")
                    ),
                    "contexts_used": len(final_state.get("top_contexts", [])),
                    "retrieval_count": len(final_state.get("retrieval_results", [])),
                    "image_count": len(final_state.get("image_descriptions", [])) if final_state.get("image_descriptions") else 0,
                    "error": final_state.get("error"),
                    "timestamp": datetime.now(timezone.utc).isoformat()
                },
                "complete": True
            }
        else:
            yield {
                "type": "complete",
                "thread_id": session_id,
                "response": {
                    "session_id": session_id,
                    "final_response": "No response generated",
                    "summarized_response": "No response generated",
                    "contexts_used": 0,
                    "retrieval_count": 0,
                    "image_count": 0,
                    "error": "Graph did not produce output",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                },
                "complete": True
            }

    except Exception as e:
        logger.error(f"Error streaming query: {str(e)}")
        yield {"type": "error", "error": str(e), "complete": True}


@router.post("/query")
async def stream_query(
    query: str = Form(None),
    session_id: str = Form(None),
    audio: UploadFile = File(None),
    images: List[UploadFile] = File(None)
):
    """Stream query processing supporting audio (speech-to-text), text query, and image attachments."""
    try:
        if not audio and not query:
            raise HTTPException(
                status_code=400,
                detail="Either 'query' (text) or 'audio' file must be provided"
            )
        
        if audio:
            await _validate_audio_file(audio)
            logger.info(f"Audio file validated: {audio.filename}")
        
        if images and len(images) > 2:
            raise HTTPException(
                status_code=400,
                detail=f"Maximum 2 images allowed, but {len(images)} were provided"
            )
        
        if images:
            for image_file in images:
                await _validate_image_file(image_file)

        final_query = None
        if audio:
            final_query = await _transcribe_audio(audio)
        elif query:
            final_query = query
        
        image_data_list = []
        if images:
            for image_file in images:
                image_bytes = await image_file.read()
                image_data = ImageData(
                    image_bytes=image_bytes,
                    filename=image_file.filename,
                    mime_type=image_file.content_type
                )
                image_data_list.append(image_data)
            logger.info(f"All {len(images)} images processed")
        
        return await create_sse_stream(
            _stream_graph(
                query=final_query,
                images=image_data_list if image_data_list else None,
                is_voice=bool(audio),
                session_id=session_id
            )
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))