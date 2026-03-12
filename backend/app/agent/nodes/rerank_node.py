import json
from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langsmith import traceable

from app.agent.schema import AgentState, RetrievalResult, RerankResult
from app.core.config import get_settings
from app.utils.logger_utils import get_logger
from app.agent.prompts import get_rerank_prompt

logger = get_logger(__name__)
settings = get_settings()


class RerankNode:
    """Reranks retrieved chunks using LLM for improved relevance."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE_URL,
            temperature=settings.OPENAI_TEMPERATURE,
            max_tokens=settings.OPENAI_MAX_TOKENS,
            streaming=False,
        )
    
    def _format_chunks_for_reranking(
        self,
        query: str,
        chunks: List[RetrievalResult]
    ) -> str:
        """Format chunks and query for LLM reranking."""
        formatted = f"Query: {query}\n\nRetrieved Chunks:\n\n"
        
        for idx, chunk in enumerate(chunks, 1):
            formatted += f"Chunk {idx}:\n"
            formatted += f"Content: {chunk.content}\n"
            formatted += f"Type: {chunk.chunk_type}\n"
            formatted += f"Similarity Score: {chunk.similarity_score:.4f}\n"
            formatted += f"---\n\n"
        
        return formatted
    
    def _parse_rerank_response(
        self,
        response: str,
        chunks: List[RetrievalResult]
    ) -> List[RerankResult]:
        """Parse LLM reranking response to extract structured results."""
        try:
            cleaned_response = response.strip()
            
            if cleaned_response.startswith('```'):
                lines = cleaned_response.split('\n')
                cleaned_response = '\n'.join(
                    line for line in lines
                    if not line.strip().startswith('```')
                )
            
            json_start = cleaned_response.find('[')
            json_end = cleaned_response.rfind(']') + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = cleaned_response[json_start:json_end]
                json_str = json_str.replace('\n', ' ').replace('\r', '')
                json_str = json_str.replace(',]', ']').replace(', ]', ']')
                json_str = json_str.replace(',}', '}').replace(', }', '}')
                
                rerank_data = json.loads(json_str)
                
                results = []
                for item in rerank_data:
                    chunk_idx = item.get("chunk_index", 1) - 1
                    if 0 <= chunk_idx < len(chunks):
                        chunk = chunks[chunk_idx]
                        results.append(
                            RerankResult(
                                chunk_id=chunk.chunk_id,
                                content=chunk.content,
                                metadata=chunk.metadata,
                                relevance_score=item.get("relevance_score", 0.5),
                                rank_position=item.get("rank", len(results) + 1),
                                reasoning=item.get("reasoning", "")
                            )
                        )
                
                return results
            else:
                logger.warning("Could not parse JSON, using fallback ranking")
                return self._create_fallback_results(chunks)
                
        except Exception as e:
            logger.error(f"Error parsing rerank response: {str(e)}")
            logger.debug(f"Problematic response: {response[:500]}...")
            return self._create_fallback_results(chunks)
    
    def _create_fallback_results(
        self,
        chunks: List[RetrievalResult]
    ) -> List[RerankResult]:
        """Create fallback results using similarity scores."""
        return [
            RerankResult(
                chunk_id=chunk.chunk_id,
                content=chunk.content,
                metadata=chunk.metadata,
                relevance_score=chunk.similarity_score,
                rank_position=idx + 1,
                reasoning="Fallback ranking based on similarity score"
            )
            for idx, chunk in enumerate(chunks)
        ]
    
    @traceable(name="rerank", run_type="chain")
    async def process(self, state: AgentState) -> AgentState:
        """Rerank retrieved chunks using LLM for relevance scoring."""
        try:
            retrieval_results = state.get("retrieval_results", [])
            
            if not retrieval_results:
                logger.warning("No retrieval results to rerank")
                state["reranked_results"] = []
                state["top_contexts"] = []
                return state
            
            query = state.get("processed_query", state["query"])
            chunks_text = self._format_chunks_for_reranking(query, retrieval_results)
            system_prompt = get_rerank_prompt()
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=chunks_text)
            ]
            
            response = await self.llm.ainvoke(messages)
            llm_response = response.content
            
            reranked = self._parse_rerank_response(llm_response, retrieval_results)
            reranked.sort(key=lambda x: x.relevance_score, reverse=True)
            
            top_k = min(5, len(reranked))
            top_contexts = [result.content for result in reranked[:top_k]]
            
            state["reranked_results"] = reranked
            state["top_contexts"] = top_contexts
            
            logger.info(
                f"Reranked {len(reranked)} chunks, selected top {len(top_contexts)}"
            )
            return state
            
        except Exception as e:
            logger.error(f"Error in rerank node: {str(e)}")
            state["error"] = f"Reranking error: {str(e)}"
            retrieval_results = state.get("retrieval_results", [])
            state["top_contexts"] = [r.content for r in retrieval_results[:5]]
            return state


rerank_node = RerankNode()