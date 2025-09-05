from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from document_retriever_api.db.models.user import User
from document_retriever_api.schemas.document import TaskStatus
from document_retriever_api.api.deps import get_current_active_user
from document_retriever_api.workers.worker import celery_app
from document_retriever_api.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """Get the status of a Celery task."""
    task_result = celery_app.AsyncResult(task_id)
    
    if task_result.state == "PENDING":
        response = {
            "task_id": task_id,
            "status": "pending",
            "result": None,
            "error": None
        }
    elif task_result.state == "PROGRESS":
        # Handle progress updates for batch tasks
        meta = task_result.info or {}
        response = {
            "task_id": task_id,
            "status": "processing",
            "result": {
                "status": meta.get("status", "processing"),
                "total_documents": meta.get("total_documents", 0),
                "processed_count": meta.get("processed_count", 0),
                "successful_count": meta.get("successful_count", 0),
                "failed_count": meta.get("failed_count", 0),
                "current_document": meta.get("current_document"),
                "results": meta.get("results", []),
                "progress_percentage": meta.get("progress_percentage", 0)
            },
            "error": None
        }
    elif task_result.state == "SUCCESS":
        response = {
            "task_id": task_id,
            "status": "completed",
            "result": task_result.result,
            "error": None
        }
    elif task_result.state == "FAILURE":
        # Extract exception information from task result
        exc_info = task_result.info
        exc_type = None
        exc_message = None
        
        if isinstance(exc_info, Exception):
            exc_type = type(exc_info).__name__
            exc_message = str(exc_info)
        elif isinstance(exc_info, dict):
            exc_type = exc_info.get("exc_type")
            exc_message = exc_info.get("exc_message", str(exc_info))
            # Check if this was a cancellation
            if exc_message and "cancelled" in exc_message.lower():
                response = {
                    "task_id": task_id,
                    "status": "cancelled",
                    "result": {
                        "status": "cancelled",
                        "total_documents": exc_info.get("total_documents", 0),
                        "processed_count": exc_info.get("processed_count", 0),
                        "successful_count": exc_info.get("successful_count", 0),
                        "failed_count": exc_info.get("failed_count", 0),
                        "current_document": exc_info.get("current_document"),
                        "results": exc_info.get("results", []),
                        "progress_percentage": exc_info.get("progress_percentage", 0)
                    },
                    "error": "Task was cancelled by user",
                    "exc_type": exc_type,
                    "exc_message": exc_message
                }
                return response
        else:
            exc_message = str(exc_info)
        
        response = {
            "task_id": task_id,
            "status": "failed",
            "result": None,
            "error": exc_message,
            "exc_type": exc_type,
            "exc_message": exc_message
        }
    elif task_result.state == "REVOKED":
        response = {
            "task_id": task_id,
            "status": "cancelled",
            "result": None,
            "error": "Task was cancelled by user"
        }
    else:
        response = {
            "task_id": task_id,
            "status": task_result.state,
            "result": task_result.info,
            "error": None
        }
    
    return response


@router.post("/{task_id}/cancel")
async def cancel_task(
    task_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Cancel a running Celery task."""
    try:
        task_result = celery_app.AsyncResult(task_id)
        
        if task_result.state in ["PENDING", "PROGRESS"]:
            # Revoke the task
            celery_app.control.revoke(task_id, terminate=True, signal="SIGTERM")
            
            logger.info(f"Task {task_id} cancelled by user {current_user.username}")
            
            return {
                "task_id": task_id,
                "status": "cancelled",
                "message": "Task cancellation requested successfully"
            }
        elif task_result.state == "SUCCESS":
            raise HTTPException(400, "Cannot cancel a completed task")
        elif task_result.state == "FAILURE":
            raise HTTPException(400, "Cannot cancel a failed task")
        else:
            raise HTTPException(400, f"Cannot cancel task in state: {task_result.state}")
            
    except Exception as e:
        logger.error(f"Failed to cancel task {task_id}: {e}")
        raise HTTPException(500, f"Failed to cancel task: {str(e)}")


@router.get("/active")
async def list_active_tasks(
    current_user: User = Depends(get_current_active_user)
):
    """List all active tasks (pending and in progress)."""
    try:
        # Get active tasks from Celery
        active_tasks = celery_app.control.inspect().active()
        reserved_tasks = celery_app.control.inspect().reserved()
        
        tasks = []
        
        # Process active tasks
        if active_tasks:
            for worker, worker_tasks in active_tasks.items():
                for task in worker_tasks:
                    tasks.append({
                        "task_id": task["id"],
                        "name": task["name"],
                        "status": "processing",
                        "worker": worker,
                        "args": task.get("args", []),
                        "kwargs": task.get("kwargs", {}),
                        "time_start": task.get("time_start"),
                        "acknowledged": task.get("acknowledged", False)
                    })
        
        # Process reserved (pending) tasks
        if reserved_tasks:
            for worker, worker_tasks in reserved_tasks.items():
                for task in worker_tasks:
                    tasks.append({
                        "task_id": task["id"],
                        "name": task["name"],
                        "status": "pending",
                        "worker": worker,
                        "args": task.get("args", []),
                        "kwargs": task.get("kwargs", {}),
                        "time_start": None,
                        "acknowledged": False
                    })
        
        logger.info(f"Retrieved {len(tasks)} active tasks for user {current_user.username}")
        
        return {
            "tasks": tasks,
            "total": len(tasks)
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve active tasks: {e}")
        raise HTTPException(500, f"Failed to retrieve active tasks: {str(e)}")
