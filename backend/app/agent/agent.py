import os
from datetime import datetime
from typing import Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from app.agent.schema import AgentState
from app.agent.nodes.image_to_text_node import image_to_text_node
from app.agent.nodes.embed_node import embed_node
from app.agent.nodes.retrieve_node import retrieve_node
from app.agent.nodes.rerank_node import rerank_node
from app.agent.nodes.answer_node import answer_node
from app.agent.nodes.validate_node import validate_node
from app.core.config import get_settings
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)
settings = get_settings()


class LifeBuddyAgent:
    """LangGraph agent for LifeBuddy with streaming support."""
    
    def __init__(self):
        if settings.LANGSMITH_API_KEY:
            self._setup_langsmith()
        
        self.workflow = self._build_workflow()
        self.graph = self.workflow.compile()
    
    def _setup_langsmith(self):
        """Configure LangSmith tracing."""
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.LANGSMITH_API_KEY
        os.environ["LANGSMITH_PROJECT"] = settings.LANGSMITH_PROJECT
    
    def _build_workflow(self) -> StateGraph:
        """Build LangGraph workflow with all nodes and edges."""
        workflow = StateGraph(AgentState)

        workflow.add_node("image_to_text", image_to_text_node.process)
        workflow.add_node("embed", embed_node.process)
        workflow.add_node("retrieve", retrieve_node.process)
        workflow.add_node("rerank", rerank_node.process)
        workflow.add_node("answer", answer_node.process)
        workflow.add_node("validate", validate_node.process)
        
        workflow.set_entry_point("image_to_text")
        
        workflow.add_edge("image_to_text", "embed")
        workflow.add_edge("embed", "retrieve")
        workflow.add_edge("retrieve", "rerank")
        workflow.add_edge("rerank", "answer")
        workflow.add_edge("answer", "validate")
        workflow.add_edge("validate", END)
        
        return workflow
    
    async def initialize_memory(self):
        """Initialize memory checkpointer for conversation persistence."""
        try:
            self.graph = self.workflow.compile(checkpointer=MemorySaver())
        except Exception as e:
            logger.error(f"Failed to initialize memory checkpointer: {e}")


agent = LifeBuddyAgent()
graph = agent.graph