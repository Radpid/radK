from typing import Dict, List, Any, Optional
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage
from document_retriever_api.core.logging import get_logger

from document_retriever_api.llm.agent.chat_agent.models import ChatAgentState, ChatType
from document_retriever_api.llm.agent.chat_agent.planner_agent import PlannerAgent
from document_retriever_api.llm.agent.chat_agent.reranker_agent import RerankerAgent
from document_retriever_api.llm.agent.chat_agent.executor_agent import ExecutorAgent

logger = get_logger(__name__)

class ChatAgentOrchestrator:
    """Main orchestrator that coordinates all chat agent sub-agents"""
    
    def __init__(self):
        self.planner_agent = PlannerAgent()
        self.reranker_agent = RerankerAgent()
        self.executor_agent = ExecutorAgent()
        
        # Create the graph
        self.graph = self._create_graph()
    
    def _create_graph(self) -> StateGraph:
        """Create the LangGraph workflow with sub-agents"""
        workflow = StateGraph(ChatAgentState)
        
        # Add nodes for each sub-agent
        workflow.add_node("planner", self._planner_node)
        workflow.add_node("reranker", self._reranker_node)
        workflow.add_node("executor", self._executor_node)
        
        # Add conditional routing based on chat type
        workflow.add_conditional_edges(
            "planner",
            self._should_rerank,
            {
                "reranker": "reranker",
                "executor": "executor"
            }
        )
        
        # Add edges
        workflow.add_edge("reranker", "executor")
        workflow.add_edge("executor", END)
        
        # Set entry point
        workflow.set_entry_point("planner")
        
        # Compile without checkpointer to avoid configurable keys issue
        return workflow.compile()
    
    def _should_rerank(self, state: ChatAgentState) -> str:
        """Determine if reranking is needed based on chat type"""
        chat_type = state.get("chat_type")
        documents = state.get("documents")
        
        # Only rerank for PATIENT queries that have documents
        if (chat_type == ChatType.PATIENT or chat_type == ChatType.MEDICALSUMMARY) and documents:
            return "reranker"
        else:
            return "executor"
    
    async def _planner_node(self, state: ChatAgentState) -> ChatAgentState:
        """Wrapper for planner agent"""
        return await self.planner_agent.execute(state)
    
    async def _reranker_node(self, state: ChatAgentState) -> ChatAgentState:
        """Wrapper for reranker agent"""
        return await self.reranker_agent.execute(state)
    
    async def _executor_node(self, state: ChatAgentState) -> ChatAgentState:
        """Wrapper for executor agent"""
        return await self.executor_agent.execute(state)
    
    async def process_chat(
        self, 
        messages: List[BaseMessage], 
        user_input: str,
        stream_id: str,
        documents: Optional[Dict[str, List[Dict[str, Any]]]] = None
    ) -> ChatAgentState:
        """Process a chat request through the LangGraph workflow"""
        initial_state: ChatAgentState = {
            "messages": messages,
            "user_input": user_input,
            "chat_type": None,
            "prompt_template": None,
            "prompt_args": None,
            "response": None,
            "error": None,
            "stream_id": stream_id,
            "documents": documents
        }
        
        # Run the graph
        result = await self.graph.ainvoke(initial_state)
        return result 