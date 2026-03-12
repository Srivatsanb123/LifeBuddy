from typing import List
from langsmith import traceable

from app.agent.schema import AgentState, RetrievalResult
from app.core.config import get_settings
from app.utils.logger_utils import get_logger
from app.crud.retrieval_crud import retrieval_crud
from app.database.session_sql import get_db

logger = get_logger(__name__)
settings = get_settings()


class RetrieveNode:
    """Retrieves relevant chunks from database using vector similarity."""
    
    async def retrieve_chunks(
        self,
        query_embedding: List[float],
        top_k: int = None,
        similarity_threshold: float = None
    ) -> List[RetrievalResult]:
        """Retrieve similar chunks from database using vector search."""
        try:
            top_k = top_k or settings.TOP_K_RESULTS
            similarity_threshold = similarity_threshold or settings.SIMILARITY_THRESHOLD
            
            async for session in get_db():
                results = await retrieval_crud.retrieve_similar_chunks(
                    db=session,
                    query_embedding=query_embedding,
                    top_k=top_k,
                    similarity_threshold=similarity_threshold
                )
                
                retrieval_results = [
                    RetrievalResult(
                        chunk_id=result.chunk_id,
                        content=result.content,
                        metadata=result.metadata,
                        similarity_score=result.similarity_score,
                        chunk_type=result.chunk_type
                    )
                    for result in results
                ]
                
                logger.info(f"Retrieved {len(retrieval_results)} chunks")
                return retrieval_results
                
        except Exception as e:
            logger.error(f"Error retrieving chunks: {str(e)}")
            raise
    
    @traceable(name="retrieve", run_type="retriever")
    async def process(self, state: AgentState) -> AgentState:
        """Retrieve relevant chunks based on query embedding."""
        try:
            query_embedding = state.get("query_embedding")
            
            if not query_embedding:
                logger.error("No query embedding found in state")
                state["error"] = "No query embedding available"
                state["retrieval_results"] = []
                return state
            
            results = await self.retrieve_chunks(query_embedding)
            state["retrieval_results"] = results
            
            logger.info(f"Retrieved {len(results)} results")
            return state
            
        except Exception as e:
            logger.error(f"Error in retrieve node: {str(e)}")
            state["error"] = f"Retrieval error: {str(e)}"
            state["retrieval_results"] = []
            return state


retrieve_node = RetrieveNode()