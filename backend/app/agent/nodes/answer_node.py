from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langsmith import traceable

from app.agent.schema import AgentState
from app.core.config import get_settings
from app.utils.logger_utils import get_logger
from app.agent.prompts import get_answer_prompt

logger = get_logger(__name__)
settings = get_settings()


class AnswerNode:
    """Generates answers using LLM based on retrieved context."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE_URL,
            temperature=settings.OPENAI_TEMPERATURE,
            max_tokens=settings.OPENAI_MAX_TOKENS,
            streaming=False
        )
    
    def _format_context(self, contexts: List[str]) -> str:
        """Format retrieved contexts for LLM prompt."""
        formatted = "Retrieved Context:\n\n"
        for idx, context in enumerate(contexts, 1):
            formatted += f"[Context {idx}]\n{context}\n\n"
        return formatted
    
    @traceable(name="answer", run_type="llm")
    async def process(self, state: AgentState) -> AgentState:
        """Generate answer using LLM with retrieved contexts."""
        try:
            query = state.get("processed_query", state["query"])
            top_contexts = state.get("top_contexts", [])
            
            if not top_contexts:
                logger.warning("No contexts available for answer generation")
                state["generated_answer"] = (
                    "I don't have enough information to answer your question."
                )
                state["answer_metadata"] = {"contexts_used": 0}
                return state
            
            context_text = self._format_context(top_contexts)
            system_prompt = get_answer_prompt()
            
            # Check for voice mode
            is_voice = state.get("is_voice", False)
            
            instruction = "Please provide a comprehensive answer based on the context provided."
            if is_voice:
                instruction = (
                    "Please provide a CONCISE, spoken-language answer (max 2-3 sentences). "
                    "Focus only on the most critical immediate actions. "
                    "Do NOT use markdown headers or lists. Write like you are speaking to someone in an emergency."
                )

            user_message = (
                f"{context_text}\n\nQuestion: {query}\n\n"
                f"{instruction}"
            )
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]
            
            response = await self.llm.ainvoke(messages)
            generated_answer = response.content
            
            state["generated_answer"] = generated_answer
            state["answer_metadata"] = {
                "contexts_used": len(top_contexts),
                "model": settings.OPENAI_MODEL,
                "temperature": settings.OPENAI_TEMPERATURE
            }
            
            logger.info(f"Generated answer using {len(top_contexts)} contexts")
            return state
            
        except Exception as e:
            logger.error(f"Error in answer node: {str(e)}")
            state["error"] = f"Answer generation error: {str(e)}"
            state["generated_answer"] = "Error generating answer."
            return state


answer_node = AnswerNode()