
from pydantic import BaseModel
from typing import Optional, Dict, Any, List, Tuple
import json
import redis.asyncio as redis
from langchain_core.messages import BaseMessage 
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger
from document_retriever_api.llm.agent.chat_agent import ChatAgentOrchestrator as ChatAgent

logger = get_logger(__name__)


class LangGraphChatRequest(BaseModel):
    messages: List[BaseMessage]
    patient_id: str
    user_input: str
    documents: Optional[Dict[str, List[Dict[str, Any]]]] = None  # Add documents field

class RedisSessionManager:
    """Manages LangGraph chat sessions using Redis for multi-worker compatibility."""
    
    def __init__(self):
        self.redis_client = None
        self.session_prefix = "langgraph_chat_session:"
        self.session_ttl = 300  # 5 minutes TTL for sessions
    
    async def initialize(self):
        """Initialize Redis connection."""
        if not self.redis_client:
            redis_url = settings.redis_url
            self.redis_client = redis.from_url(redis_url, decode_responses=False)
    
    async def store_session(self, stream_id: str, request: LangGraphChatRequest, session_id: str):
        """Store a chat session in Redis (only serializable data)."""
        await self.initialize()
        
        # Only store the serializable request data
        session_data = {
            'request': request.dict(),  # Convert Pydantic model to dict
            'session_id': session_id
        }
        
        # Store as JSON (no need for pickle since we're only storing simple data)
        json_data = json.dumps(session_data)
        
        # Store in Redis with TTL
        key = f"{self.session_prefix}{stream_id}"
        await self.redis_client.setex(key, self.session_ttl, json_data.encode('utf-8'))
        logger.info(f"Stored LangGraph chat session {stream_id} in Redis")
    
    async def get_session(self, stream_id: str) -> Optional[Tuple[ChatAgent, LangGraphChatRequest, str]]:
        """Retrieve a chat session from Redis and recreate ChatAgent."""
        await self.initialize()
        
        key = f"{self.session_prefix}{stream_id}"
        json_data = await self.redis_client.get(key)
        
        if json_data:
            try:
                session_data = json.loads(json_data.decode('utf-8'))
                # Reconstruct the request from dict
                request = LangGraphChatRequest(**session_data['request'])
                # Create a fresh ChatAgent instance (this is safe since it's stateless)
                chat_agent_instance = ChatAgent()
                return (chat_agent_instance, request, session_data['session_id'])
            except Exception as e:
                logger.error(f"Failed to deserialize session {stream_id}: {e}")
                return None
        
        return None
    
    async def delete_session(self, stream_id: str):
        """Delete a chat session from Redis."""
        await self.initialize()
        
        key = f"{self.session_prefix}{stream_id}"
        await self.redis_client.delete(key)
        logger.info(f"Deleted LangGraph chat session {stream_id} from Redis")
    
    async def session_exists(self, stream_id: str) -> bool:
        """Check if a session exists in Redis."""
        await self.initialize()
        
        key = f"{self.session_prefix}{stream_id}"
        return await self.redis_client.exists(key) > 0