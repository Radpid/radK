from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from langgraph.config import get_stream_writer
from document_retriever_api.core.logging import get_logger


logger = get_logger(__name__)

class BaseAgent(ABC):
    """Base class for all chat agent sub-agents"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = get_logger(f"{__name__}.{name}")
    
    def _get_stream_writer(self):
        """Get the stream writer for sending events"""
        return get_stream_writer()
    
    def _send_event(self, event_type: str, **kwargs):
        """Send an event through the stream writer"""
        try:
            writer = self._get_stream_writer()
            event = {
                "type": event_type,
                **kwargs
            }
            writer(event)
        except Exception as e:
            self.logger.error(f"Failed to send event {event_type}: {e}")
    
    @abstractmethod
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's logic"""
        pass
    
    def _log_execution(self, state: Dict[str, Any]):
        """Log the start of agent execution"""
        self.logger.info(f"Executing {self.name} agent")
    
    def _log_completion(self, state: Dict[str, Any]):
        """Log the completion of agent execution"""
        self.logger.info(f"Completed {self.name} agent execution")
    
    def _handle_error(self, error: Exception, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle errors in agent execution"""
        error_msg = f"{self.name} agent error: {str(error)}"
        self.logger.error(error_msg)
        return {
            **state,
            "error": error_msg
        } 