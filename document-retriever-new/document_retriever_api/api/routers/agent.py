# Standard library imports
import json
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any
from uuid import uuid4

# Third-party imports
from fastapi import APIRouter, HTTPException, Depends
from sse_starlette.sse import EventSourceResponse

# Local imports
from document_retriever_api.api.deps import get_current_active_user
from document_retriever_api.api.routers.agent_deps.redis_session_manager import RedisSessionManager, LangGraphChatRequest
from document_retriever_api.core.logging import get_logger
from document_retriever_api.db.models.user import User
from document_retriever_api.llm.agent.chat_agent import ChatAgentOrchestrator as ChatAgent, ChatAgentState

logger = get_logger(__name__)

# Initialize Redis session manager
redis_session_manager = RedisSessionManager()


@asynccontextmanager
async def lifespan(app: APIRouter):
    """Handles global initialization and cleanup."""
    await chat_routes_startup()
    yield  # FastAPI starts here
    # Cleanup (if needed)
    await chat_routes_shutdown()
    print("Chat Routes shutdown.")

async def chat_routes_startup():
    logger.info("✅ Chat routes initialized successfully.")

async def chat_routes_shutdown():
    logger.info("✅ Chat routes closed.")

router = APIRouter(lifespan=lifespan)


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


# Initialize chat agent
chat_agent = ChatAgent()



@router.post("/chat/start")
async def start_langgraph_chat(request: LangGraphChatRequest):
    """
    Start a LangGraph chat session and return a stream ID.
    
    Args:
        request (LangGraphChatRequest): The request containing messages, editor state, and user input.
    
    Returns:
        Dict: Contains the stream_id for the chat session.
    """
    # Generate unique stream ID
    stream_id = str(uuid4())
    
    logger.info(f"Starting LangGraph chat session {stream_id} with {len(request.messages)} messages")
    
    try:
        # Validate the request
        if not request.messages:
            raise HTTPException(status_code=400, detail="Messages cannot be empty")
        
        if not request.user_input:
            raise HTTPException(status_code=400, detail="User input cannot be empty")
        
        # Create initial state to test ChatAgent initialization
        initial_state: ChatAgentState = {
            "messages": request.messages,
            "patient_id": patient_id,
            "source": source,
            "user_input": request.user_input,
            "chat_type": None,
            "prompt_template": None,
            "prompt_args": None,
            "response": None,
            "error": None,
            "stream_id": stream_id,
            "documents": request.documents
        }
        
        # Test that ChatAgent can handle the initial state (this will trigger any lazy initialization)
        logger.info(f"Testing ChatAgent initialization for session {stream_id}")
        try:
            # This will trigger any lazy initialization of the ChatAgent
            test_iterator = chat_agent.graph.astream(initial_state, stream_mode="custom")
            # Get the first item to ensure initialization is complete
            first_chunk = await anext(test_iterator, None)
            if first_chunk:
                logger.info(f"ChatAgent initialized successfully for session {stream_id}")
        except Exception as e:
            logger.error(f"ChatAgent initialization failed for session {stream_id}: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to initialize ChatAgent: {str(e)}")
        
        # Store the chat session in Redis only after successful initialization
        await redis_session_manager.store_session(stream_id, request, stream_id)
        
        # Verify the session was stored correctly
        if not await redis_session_manager.session_exists(stream_id):
            raise HTTPException(status_code=500, detail="Failed to create chat session")
        
        logger.info(f"Successfully created and initialized LangGraph chat session {stream_id}")
    
        return {"stream_id": stream_id}
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Error creating LangGraph chat session {stream_id}: {e}")
        # Clean up if session was partially created
        await redis_session_manager.delete_session(stream_id)
        raise HTTPException(status_code=500, detail=f"Failed to create chat session: {str(e)}")

@router.post("/chat/cancel/{stream_id}")
async def cancel_langgraph_chat(stream_id: str):
    """Cancel an active LangGraph chat session"""
    if await redis_session_manager.session_exists(stream_id):
        # Note: ChatAgent doesn't have a cancel method yet, but we can clean up the session
        await redis_session_manager.delete_session(stream_id)
        logger.info(f"Cancelled LangGraph chat session {stream_id}")
        return {"message": f"LangGraph chat session {stream_id} cancelled successfully"}
    else:
        raise HTTPException(status_code=404, detail="LangGraph chat session not found")

@router.post("/chat/stream/{stream_id}")
async def stream_langgraph_chat(stream_id: str, current_user: User = Depends(get_current_active_user)):
    """
    SSE endpoint for streaming LangGraph chat agent updates.
    
    Args:
        stream_id (str): The stream ID from the start_langgraph_chat endpoint.
    
    Returns:
        EventSourceResponse: A server-sent events response with streaming updates from planner and executor.
    """
    
    logger.info(f"Starting LangGraph chat stream for session {stream_id}")
    
    async def event_generator():
        try:
            # Check if session exists in Redis
            session_data = await redis_session_manager.get_session(stream_id)
            if not session_data:
                yield f"{stream_id}: {json.dumps({'type': 'error', 'message': 'LangGraph chat session not found', 'stream_id': stream_id})}\n\n"
                return
            
            chat_agent_instance, request, session_id = session_data
            
            # Send start event
            yield f"{stream_id}: {json.dumps({'type': 'langgraph_start', 'stream_id': stream_id})}\n\n"
            
            # Create initial state
            initial_state: ChatAgentState = {
                "messages": request.messages,
                "patient_id": request.patient_id,
                "source": request.source,
                "user_input": request.user_input,
                "chat_type": None,
                "prompt_template": None,
                "prompt_args": None,
                "response": None,
                "error": None,
                "stream_id": stream_id,
                "documents": request.documents
            }
            
            # Use LangGraph's native streaming
            response_start_time = datetime.utcnow()
            full_response = ""
            chat_type = None
            prompt_template = None
            
            async for chunk in chat_agent_instance.graph.astream(
                initial_state,
                stream_mode="custom"
            ):
                # The chunk will contain the custom data streamed from the nodes
                if chunk:
                    # Debug: log chunk structure
                    logger.info(f"LangGraph chunk: {chunk}")
                    
                    # Collect response content from executor_response chunks
                    if chunk.get('type') == 'executor_response' and chunk.get('content'):
                        full_response += chunk['content']
                    
                    # Also check for response in the final state
                    if chunk.get('response'):
                        full_response = chunk['response']
                    
                    # Collect metadata from chunks
                    if chunk.get('chat_type'):
                        chat_type = chunk.get('chat_type')
                    if chunk.get('prompt_template'):
                        prompt_template = chunk.get('prompt_template')
                    
                    yield f"{stream_id}: {json.dumps(chunk)}\n\n"

            
            # Clean up the session after completion
            await redis_session_manager.delete_session(stream_id)
            logger.info(f"Cleaned up LangGraph chat session {stream_id}")
            
        except Exception as e:
            logger.error(f"LangGraph chat error for session {stream_id}: {e}")
            yield f"{stream_id}: {json.dumps({'type': 'error', 'message': str(e), 'stream_id': stream_id})}\n\n"
            # Clean up on error
            await redis_session_manager.delete_session(stream_id)
    
    return EventSourceResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control",
        }
    )

@router.post("/chat/generate/{stream_id}")
async def generate_langgraph_chat(stream_id: str, current_user: User = Depends(get_current_active_user)):
    """
    Synchronous endpoint for LangGraph chat agent (non-streaming).
    
    Args:
        stream_id (str): The stream ID from the start_langgraph_chat endpoint.
    
    Returns:
        Dict: The complete chat agent response.
    """
    
    session_data = await redis_session_manager.get_session(stream_id)
    if not session_data:
        raise HTTPException(status_code=404, detail="LangGraph chat session not found")
    
    try:
        chat_agent_instance, request, session_id = session_data
        logger.info(f"Processing LangGraph chat sync for session {stream_id}")
        

        response_start_time = datetime.utcnow()
        
        result = await chat_agent_instance.process_chat(
            messages=request.messages,
            patient_id=request.patient_id,
            source=request.source,
            user_input=request.user_input,
            stream_id=stream_id,
            documents=request.documents
        )
        
        # Store the LangGraph response
        response_time = (datetime.utcnow() - response_start_time).total_seconds() * 1000
        response_content = result.get("response", str(result))
        
        
        # Clean up the session after completion
        await redis_session_manager.delete_session(stream_id)
        
        return {
            "success": True,
            "chat_type": result.get("chat_type"),
            "prompt_template": result.get("prompt_template"),
            "response": result.get("response"),
            "error": result.get("error"),
            "stream_id": stream_id
        }
        
    except Exception as e:
        logger.error(f"LangGraph chat sync error for session {stream_id}: {e}")

        # Clean up on error
        await redis_session_manager.delete_session(stream_id)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/chat/status/{stream_id}")
async def check_langgraph_chat_status(stream_id: str):
    """
    Check if a LangGraph chat session exists and is ready.
    
    Args:
        stream_id (str): The stream ID to check.
    
    Returns:
        Dict: Contains the session status.
    """
    if await redis_session_manager.session_exists(stream_id):
        return {
            "stream_id": stream_id,
            "status": "ready",
            "exists": True,
            "timestamp": datetime.now().isoformat()
        }
    else:
        return {
            "stream_id": stream_id,
            "status": "not_found",
            "exists": False,
            "timestamp": datetime.now().isoformat()
        }


