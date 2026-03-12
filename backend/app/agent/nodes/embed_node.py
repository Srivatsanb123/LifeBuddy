import asyncio
from typing import List
from langsmith import traceable
from langchain_huggingface import HuggingFaceEmbeddings

from app.agent.schema import AgentState
from app.core.config import get_settings
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)
settings = get_settings()


class EmbedNode:
    """Creates embeddings from text queries using HuggingFace models."""
    
    def __init__(self):
        self.hf_embeddings = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
    
    async def create_embedding(self, text: str) -> List[float]:
        """Create embedding vector for input text."""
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
    
    @traceable(name="embed", run_type="chain")
    async def process(self, state: AgentState) -> AgentState:
        """Create embedding from processed query text."""
        try:
            processed_query = state.get("processed_query", state["query"])
            embedding = await self.create_embedding(processed_query)
            state["query_embedding"] = embedding
            
            logger.info(f"Created embedding with dimension: {len(embedding)}")
            return state
            
        except Exception as e:
            logger.error(f"Error in embed node: {str(e)}")
            state["error"] = f"Embedding error: {str(e)}"
            return state


embed_node = EmbedNode()