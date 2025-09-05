from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Body, Path
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from document_retriever_api.db.session import get_db
from document_retriever_api.db.models.user import User
from document_retriever_api.core.security import create_access_token, verify_token, security
from document_retriever_api.schemas.user import UserLogin, Token
from document_retriever_api.api.deps import get_current_active_user
from document_retriever_api.core.logging import get_logger
from document_retriever_api.core.config import settings
from ldap3 import Server, Connection, ALL
from typing import Optional, Dict, Any
from document_retriever_api.services.retrieval import REGISTRY

router = APIRouter()
logger = get_logger(__name__)


@router.post("/login", response_model=Token)
async def login(
    login_data: UserLogin = Body(...),
    db: AsyncSession = Depends(get_db)
):
    """Authenticate user using LDAP and return a JWT token with optional retriever authentication."""
    username = login_data.username
    password = login_data.password
    role = login_data.role or "user"
    retriever_credentials = getattr(login_data, 'retriever_credentials', None)

    if settings.use_mock_auth:
        # Mock authentication - bypass LDAP but create user in database
        logger.info(f"Using mock authentication for user {username}")
        
        # Validate mock user if restrictions are configured
        if settings.mock_auth_allowed_users:
            allowed_users = [u.strip() for u in settings.mock_auth_allowed_users.split(",")]
            if username not in allowed_users:
                logger.warning(f"Mock authentication denied for user {username} - not in allowed list")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Mock authentication not allowed for this user",
                    headers={"WWW-Authenticate": "Bearer"},
                )
        
        # Create or get user from database (same as LDAP flow)
        result = await db.execute(
            select(User).where(User.username == username)
        )
        user = result.scalar_one_or_none()
        
        if not user:
            # Create user in database if it doesn't exist
            user = User(
                username=username,
                email=f"{username}@uniklinik-freiburg.de",
                hashed_password="",  # Not used with mock auth
                is_active=True,
                is_superuser=(role == "admin")
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
            logger.info(f"Created new user {username} via mock authentication")
        
        # Initialize token data (same as LDAP flow)
        token_data = {
            "sub": username,
            "role": role,
            "user_id": user.id
        }
        
        # Authenticate with retrievers if credentials provided (same as LDAP flow)
        if retriever_credentials:
            retriever_auth_params = await authenticate_retrievers(retriever_credentials)
            if retriever_auth_params:
                token_data["retriever_auth"] = retriever_auth_params
        
        # Create access token (same as LDAP flow)
        access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = create_access_token(
            data=token_data, 
            expires_delta=access_token_expires
        )
        
        logger.info(f"User {username} logged in successfully via mock authentication")
        return {
            "access_token": access_token, 
            "token_type": "bearer",
            "user": username,
            "role": role
        }

    # Set up LDAP server and authenticate the user
    server = Server(settings.ldap_server_uri, get_info=ALL)
    user_dn = settings.ldap_user_dn_template.format(
        username=username, 
        base_dn=settings.ldap_base_dn
    )

    try:
        conn = Connection(server, user=user_dn, password=password)
        if conn.bind():
            # Create or get user from database
            result = await db.execute(
                select(User).where(User.username == username)
            )
            user = result.scalar_one_or_none()
            
            if not user:
                # Create user in database if it doesn't exist
                user = User(
                    username=username,
                    email=f"{username}@uniklinik-freiburg.de",  # You might want to get this from LDAP
                    hashed_password="",  # Not used with LDAP
                    is_active=True,
                    is_superuser=(role == "admin")
                )
                db.add(user)
                await db.commit()
                await db.refresh(user)
            
            # Initialize token data
            token_data = {
                "sub": username,
                "role": role,
                "user_id": user.id
            }
            
            # Authenticate with retrievers if credentials provided
            if retriever_credentials:
                retriever_auth_params = await authenticate_retrievers(retriever_credentials)
                if retriever_auth_params:
                    token_data["retriever_auth"] = retriever_auth_params
            
            # Create access token
            access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
            access_token = create_access_token(
                data=token_data, 
                expires_delta=access_token_expires
            )
            
            logger.info(f"User {username} logged in successfully via LDAP")
            return {
                "access_token": access_token, 
                "token_type": "bearer",
                "user": username,
                "role": role
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except Exception as e:
        logger.error(f"LDAP authentication failed for {username}: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.post("/login/{source}", response_model=Token)
async def login_source(
    source: str = Path(..., description="The source/retriever to authenticate with"),
    credentials: Dict[str, Any] = Body(..., description="Credentials for the specified source"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    token_credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Authenticate with a specific source/retriever and update the user's token with new authentication parameters."""
    
    # Check if the source exists in the registry
    if source not in REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Source '{source}' not found in registry. Available sources: {list(REGISTRY.keys())}"
        )
    
    try:
        # Get current token data to preserve existing authenticated sources
        current_token_data = verify_token(token_credentials.credentials)
        if not current_token_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Get existing retriever_auth from current token
        existing_retriever_auth = current_token_data.get("retriever_auth", {})
        
        # Use the existing authenticate_retrievers function
        retriever_credentials = {source: credentials}
        new_retriever_auth_params = await authenticate_retrievers(retriever_credentials)
        
        if not new_retriever_auth_params or source not in new_retriever_auth_params:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Authentication failed for {source}"
            )
        
        # Merge existing and new retriever authentication
        merged_retriever_auth = {**existing_retriever_auth, **new_retriever_auth_params}
        
        # Create token data with merged retriever authentication
        token_data = {
            "sub": current_user.username,
            "role": "admin" if current_user.is_superuser else "user",
            "user_id": current_user.id,
            "retriever_auth": merged_retriever_auth
        }
        
        # Create new access token with updated authentication data
        access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = create_access_token(
            data=token_data, 
            expires_delta=access_token_expires
        )
        
        logger.info(f"User {current_user.username} successfully authenticated with {source}")
        return {
            "access_token": access_token, 
            "token_type": "bearer",
            "user": current_user.username,
            "role": "admin" if current_user.is_superuser else "user",
            "authenticated_sources": list(merged_retriever_auth.keys())
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error authenticating with {source} for user {current_user.username}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error during {source} authentication"
        )


async def authenticate_retrievers(credentials: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Authenticate with various retrievers and return authentication parameters."""
    retriever_auth = {}
    
    # Iterate through credentials and find matching retrievers
    for retriever_name, retriever_credentials in credentials.items():
        if retriever_name in REGISTRY:
            try:
                # Get the retriever class from registry
                retriever_class = REGISTRY[retriever_name]
                retriever_instance = retriever_class()
                
                # Authenticate with the retriever
                auth_result = await retriever_instance.authenticate(retriever_credentials)
                
                if auth_result.success:
                    retriever_auth[retriever_name] = auth_result.parameters
                    logger.info(f"{retriever_name} authentication successful")
                else:
                    logger.warning(f"{retriever_name} authentication failed: {auth_result.error_message}")
            except Exception as e:
                logger.error(f"{retriever_name} authentication error: {e}")
        else:
            logger.warning(f"No retriever found for '{retriever_name}' in registry")
    
    return retriever_auth if retriever_auth else None


@router.get("/me")
async def read_users_me(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user information."""
    return {
        "username": current_user.username,
        "email": current_user.email,
        "is_active": current_user.is_active,
        "is_superuser": current_user.is_superuser
    }
