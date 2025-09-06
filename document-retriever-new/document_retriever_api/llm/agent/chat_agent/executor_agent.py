from typing import Dict, Any
from document_retriever_api.llm.agent.chat_agent.base_agent import BaseAgent
from document_retriever_api.llm.agent.chat_agent.models import ChatType
from document_retriever_api.llm.agent.async_vertex_ai_streamer import AsyncVertexAIStreamer
from document_retriever_api.llm.prompt_loader import PromptLoader
from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)

AGENT_PROMPT_FOLDER = 'document_retriever_api/llm/agent/prompts'

class ExecutorAgent(BaseAgent):
    """Agent responsible for executing the final response generation"""
    
    def __init__(self):
        super().__init__("executor")
        self.prompt_loader = PromptLoader(AGENT_PROMPT_FOLDER)
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the executor agent logic"""
        try:
            if state.get("error"):
                return state
            
            self._log_execution(state)
            
            chat_type = state["chat_type"]
            prompt_template = state["prompt_template"]
            prompt_args = state["prompt_args"]
            
            # Send executor start event
            self._send_event(
                "executor_start",
                message=f"Executing {chat_type.value} response...",
                stream_id=state["stream_id"]
            )
            
            # Configure streamer based on chat type
            enable_thinking = chat_type == ChatType.REPORT
            enable_google_search = chat_type == ChatType.WEB
            model = "gemini-2.5-flash" if chat_type == ChatType.REPORT else "gemini-2.0-flash"
            
            executor_streamer = AsyncVertexAIStreamer(
                model=model,
                enable_thinking=enable_thinking,
                show_thinking_headers_only=True,
                enable_google_search=enable_google_search
            )
            
            # Format the prompt
            prompt = self.prompt_loader.format_prompt(prompt_template, **prompt_args)
            
            # Stream the response
            async for chunk in executor_streamer.stream_response(prompt):
                if chunk["type"] in ["answer", "thinking", "thinking_header"]:
                    self._send_event(
                        "executor_response",
                        content=chunk["content"],
                        chunk_type=chunk["type"],
                        stream_id=state["stream_id"]
                    )
            
            # Send completion event
            self._send_event(
                "complete",
                message="Chat processing completed",
                stream_id=state["stream_id"]
            )
            
            # Generate final result for state
            result = await executor_streamer.generate_with_results(prompt)
            
            self._log_completion(state)
            
            return {
                **state,
                "response": result.get('final_result', '')
            }
            
        except Exception as e:
            return self._handle_error(e, state) 