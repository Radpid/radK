from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from document_retriever_api.db.session import get_db
from document_retriever_api.core.security import get_current_user
from document_retriever_api.db.models.user import User
from sqlalchemy import select
from typing import Optional, Dict, Any


async def get_current_user_db(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Get current user from database."""
    result = await db.execute(
        select(User).where(User.username == current_user["username"])
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user_db)
) -> User:
    """Get current active user."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Get current superuser."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=400, detail="The user doesn't have enough privileges"
        )
    return current_user


def get_retriever_auth_params(
    current_user: dict = Depends(get_current_user)
) -> Optional[Dict[str, Any]]:
    """Extract retriever authentication parameters from JWT token."""
    token_data = current_user.get("token_data", {})
    return token_data.get("retriever_auth")
