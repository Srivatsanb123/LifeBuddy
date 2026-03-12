
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langsmith import traceable

from app.agent.schema import AgentState
from app.core.config import get_settings
from app.utils.logger_utils import get_logger
from app.agent.prompts import get_validation_prompt, get_summarization_prompt

logger = get_logger(__name__)
settings = get_settings()


class ValidateNode:
    """Validates and refines generated answers with markdown streaming support."""
    
    def __init__(self):
        self.llm = ChatGroq(
            model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=0.5,
            max_tokens=4096,
            streaming=True
        )
        self.summarizer = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE_URL,
            temperature=0.3,
            max_tokens=2048,
            streaming=False
        )
    
    @traceable(name="validate", run_type="llm")
    async def process(self, state: AgentState) -> AgentState:
        """Validate and refine generated answer, returning only markdown response."""
        try:
            query = state.get("processed_query", state["query"])
            generated_answer = state.get("generated_answer", "")
            is_voice = state.get("is_voice", False)
            
            if not generated_answer:
                logger.error("No generated answer to validate")
                error_response = "Unable to generate an answer."
                state["final_response"] = error_response
                state["error"] = "No answer to validate"
                return state

            # OPTIMIZATION: If voice mode, the answer is already optimized. Skip validation.
            if is_voice:
                logger.info("Voice mode detected - skipping validation and summarization steps")
                state["final_response"] = generated_answer
                state["summarized_response"] = generated_answer
                return state
            
            system_prompt = get_validation_prompt()
            user_message = f"""Original Question: {query}

Generated Answer:
{generated_answer}

Please validate and refine this answer if needed. Ensure it follows all first-aid safety standards and is properly formatted in markdown.

Return ONLY the refined markdown answer. Do not include any validation metadata, JSON, or explanations."""
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]
            
            response = await self.llm.ainvoke(messages)
            validated_answer = response.content.strip()
            
            logger.info("Validation complete - answer refined and validated")
            
            state["final_response"] = validated_answer if validated_answer else generated_answer
            
            await self._generate_summarized_response(state)
            
            return state
            
        except Exception as e:
            logger.error(f"Error in validate node: {str(e)}")
            error_response = state.get("generated_answer", "Error during validation.")
            state["error"] = f"Validation error: {str(e)}"
            state["final_response"] = error_response
            return state
    
    async def _generate_summarized_response(self, state: AgentState) -> None:
        """Generate a voice-friendly summarized version of the final response."""
        try:
            final_response = state.get("final_response", "")
            query = state.get("processed_query", state.get("query", ""))
            
            if not final_response:
                logger.warning("No final response to summarize")
                return
            
            system_prompt = get_summarization_prompt()
            user_message = f"""Original Question: {query}

First-Aid Answer:
{final_response}

Please create a complete, voice-friendly summary of this answer. Make sure to include all critical action steps."""
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]
            
            response = await self.summarizer.ainvoke(messages)
            summarized = response.content.strip()
            
            state["summarized_response"] = summarized if summarized else final_response
            logger.info("Summarized response generated for voice conversion")
            
        except Exception as e:
            logger.error(f"Error generating summarized response: {str(e)}")
            state["summarized_response"] = state.get("final_response", "")


validate_node = ValidateNode()