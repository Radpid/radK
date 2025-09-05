"""
Main client class for the Document Retriever API.
"""

import asyncio
import json
from typing import Optional, List, Dict, Any, Union
from urllib.parse import urljoin
import asyncio
import threading
from typing import Any

import httpx
from pydantic import ValidationError

from .exceptions import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    TaskError,
    ValidationError as ClientValidationError,
    ConnectionError,
    TimeoutError,
)
from .models import (
    LoginRequest,
    TokenResponse,
    DocumentListResponse,
    DocumentFetchResponse,
    TaskResponse,
    TaskStatus,
    HealthResponse,
    DocumentSchema,
    DeleteResponse,
    ClientConfig,
)


import asyncio
import json
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin

import httpx
from pydantic import ValidationError

# ... imports for your exceptions and models stay the same ...

class DocumentRetrieverClient:
    """
    Client for interacting with the Document Retriever API.
    
    This client provides methods for authentication, document operations,
    task management, and health checks. Both async and sync methods are available.
    """
    
    @classmethod
    def from_token(cls, base_url: str, access_token: str, **kwargs) -> 'DocumentRetrieverClient':
        """
        Create a client instance using a stored access token.
        
        Args:
            base_url: Base URL of the API (e.g., "http://localhost:8000")
            access_token: Stored access token
            **kwargs: Additional configuration options (timeout, retries, etc.)
            
        Returns:
            DocumentRetrieverClient instance
        """
        return cls(
            base_url=base_url,
            access_token=access_token,
            **kwargs
        )
    def __init__(
        self,
        base_url: str,
        access_token: Optional[str] = None,
        timeout: int = 30,
        retries: int = 3,
        verify_ssl: bool = True,
        headers: Optional[Dict[str, str]] = None,
    ):
        try:
            self.config = ClientConfig(
                base_url=base_url.rstrip("/"),
                timeout=timeout,
                retries=retries,
                verify_ssl=verify_ssl,
                headers=headers or {},
            )
        except ValidationError as e:
            raise ClientValidationError(f"Invalid configuration: {e}")

        # Initialize with token if provided
        self._access_token = access_token
        self._is_authenticated = access_token is not None

        # two separate clients
        self._aclient: Optional[httpx.AsyncClient] = None
        self._client: Optional[httpx.Client] = None

    # ---------------------------
    # Context managers
    # ---------------------------
    async def __aenter__(self):
        await self._ensure_async_client()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.aclose()

    def __enter__(self):
        self._ensure_sync_client()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    # ---------------------------
    # Client lifecycle
    # ---------------------------
    async def _ensure_async_client(self):
        if self._aclient is None:
            self._aclient = httpx.AsyncClient(
                base_url=self.config.base_url,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl,
                headers=self._auth_headers(),
            )

    def _ensure_sync_client(self):
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.config.base_url,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl,
                headers=self._auth_headers(),
            )

    async def aclose(self):
        if self._aclient is not None:
            await self._aclient.aclose()
            self._aclient = None

    def close(self):
        if self._client is not None:
            self._client.close()
            self._client = None

    def _auth_headers(self) -> Dict[str, str]:
        h = dict(self.config.headers)
        if self._access_token:
            h["Authorization"] = f"Bearer {self._access_token}"
        return h

    @property
    def is_authenticated(self) -> bool:
        return self._is_authenticated and self._access_token is not None
    
    @property
    def access_token(self) -> Optional[str]:
        """Get the current access token."""
        return self._access_token

    # ---------------------------
    # Request helpers (shared behavior, separate impls)
    # ---------------------------
    def _handle_response(self, resp: httpx.Response) -> httpx.Response:
        if resp.status_code == 401:
            self._is_authenticated = False
            self._access_token = None
            raise AuthenticationError("Authentication failed", resp.status_code)
        if resp.status_code == 404:
            raise DocumentNotFoundError("", "", resp.status_code)
        if resp.status_code >= 400:
            detail = "Unknown error"
            try:
                payload = resp.json()
                detail = payload.get("detail", payload.get("message", detail))
            except json.JSONDecodeError:
                detail = resp.text or detail
            raise APIError(f"API error: {detail}", resp.status_code)
        return resp

    async def _request_async(
        self,
        method: str,
        endpoint: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        retry: int = 0,
    ) -> httpx.Response:
        await self._ensure_async_client()
        assert self._aclient is not None
        try:
            resp = await self._aclient.request(
                method, endpoint, json=json_body, params=params, headers=headers
            )
            return self._handle_response(resp)
        except httpx.ConnectError as e:
            raise ConnectionError(f"Failed to connect to {self.config.base_url}{endpoint}: {e}")
        except httpx.TimeoutException:
            raise TimeoutError(f"Request timed out after {self.config.timeout}s")
        except httpx.HTTPError as e:
            if retry < self.config.retries:
                await asyncio.sleep(2 ** retry)
                return await self._request_async(method, endpoint,
                                                 json_body=json_body, params=params,
                                                 headers=headers, retry=retry + 1)
            raise APIError(f"HTTP error: {e}")

    def _request_sync(
        self,
        method: str,
        endpoint: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        retry: int = 0,
    ) -> httpx.Response:
        self._ensure_sync_client()
        assert self._client is not None
        try:
            resp = self._client.request(
                method, endpoint, json=json_body, params=params, headers=headers
            )
            return self._handle_response(resp)
        except httpx.ConnectError as e:
            raise ConnectionError(f"Failed to connect to {self.config.base_url}{endpoint}: {e}")
        except httpx.TimeoutException:
            raise TimeoutError(f"Request timed out after {self.config.timeout}s")
        except httpx.HTTPError as e:
            if retry < self.config.retries:
                # simple blocking backoff
                import time
                time.sleep(2 ** retry)
                return self._request_sync(method, endpoint,
                                          json_body=json_body, params=params,
                                          headers=headers, retry=retry + 1)
            raise APIError(f"HTTP error: {e}")

    # ---------------------------
    # Auth
    # ---------------------------
    async def authenticate(self, username: str, password: str, retriever_credentials: Optional[Dict[str, Any]] = None) -> TokenResponse:
        # If we already have a token, try to validate it first
        if self._access_token:
            try:
                # Try a simple API call to validate the token
                await self._request_async("GET", "/health/live")
                # If successful, return the existing token
                return TokenResponse(
                    access_token=self._access_token,
                    token_type="bearer"
                )
            except AuthenticationError:
                # Token is invalid, clear it and re-authenticate
                self._access_token = None
                self._is_authenticated = False
        
        payload = LoginRequest(
            username=username,
            password=password,
            retriever_credentials=retriever_credentials,
        ).dict(exclude_none=True)

        resp = await self._request_async("POST", "/auth/login", json_body=payload)
        try:
            token = TokenResponse(**resp.json())
        except (json.JSONDecodeError, ValidationError) as e:
            raise AuthenticationError(f"Invalid token response: {e}")

        self._access_token = token.access_token
        self._is_authenticated = True

        # Refresh both clients’ headers to include the token
        if self._aclient:
            self._aclient.headers.update(self._auth_headers())
        if self._client:
            self._client.headers.update(self._auth_headers())

        return token

    def authenticate_sync(self, username: str, password: str, retriever_credentials: Optional[Dict[str, Any]] = None) -> TokenResponse:
        # If we already have a token, try to validate it first
        if self._access_token:
            try:
                # Try a simple API call to validate the token
                self._request_sync("GET", "/health/live")
                # If successful, return the existing token
                return TokenResponse(
                    access_token=self._access_token,
                    token_type="bearer"
                )
            except AuthenticationError:
                # Token is invalid, clear it and re-authenticate
                self._access_token = None
                self._is_authenticated = False
        
        payload = LoginRequest(
            username=username,
            password=password,
            retriever_credentials=retriever_credentials,
        ).dict(exclude_none=True)

        resp = self._request_sync("POST", "/auth/login", json_body=payload)
        try:
            token = TokenResponse(**resp.json())
        except (json.JSONDecodeError, ValidationError) as e:
            raise AuthenticationError(f"Invalid token response: {e}")

        self._access_token = token.access_token
        self._is_authenticated = True
        if self._aclient:
            self._aclient.headers.update(self._auth_headers())
        if self._client:
            self._client.headers.update(self._auth_headers())
        return token

    # ---------------------------
    # Health (async + sync)
    # ---------------------------
    async def health_live(self) -> HealthResponse:
        resp = await self._request_async("GET", "/health/live")
        return HealthResponse(**resp.json())

    def health_live_sync(self) -> HealthResponse:
        resp = self._request_sync("GET", "/health/live")
        return HealthResponse(**resp.json())

    async def health_ready(self) -> HealthResponse:
        resp = await self._request_async("GET", "/health/ready")
        return HealthResponse(**resp.json())

    def health_ready_sync(self) -> HealthResponse:
        resp = self._request_sync("GET", "/health/ready")
        return HealthResponse(**resp.json())

    # ---------------------------
    # Documents – list/fetch/metadata/file/delete
    # Each pair uses the matching helper
    # ---------------------------
    async def list_documents(self, source: str, patient_id: str,
                             query: Optional[Dict[str, Any]] = None, limit: int = 50) -> DocumentListResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        body = {"query": query, "limit": limit}
        resp = await self._request_async("POST", f"/documents/retriever/{source}/{patient_id}/list", json_body=body)
        return DocumentListResponse(**resp.json())

    def list_documents_sync(self, source: str, patient_id: str,
                            query: Optional[Dict[str, Any]] = None, limit: int = 50) -> DocumentListResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        body = {"query": query, "limit": limit}
        resp = self._request_sync("POST", f"/documents/retriever/{source}/{patient_id}/list", json_body=body)
        return DocumentListResponse(**resp.json())

    async def fetch_documents(self, source: str, external_ids: List[str]) -> DocumentFetchResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        body = {"external_ids": external_ids}
        resp = await self._request_async("POST", f"/documents/retriever/{source}/fetch", json_body=body)
        return DocumentFetchResponse(**resp.json())

    def fetch_documents_sync(self, source: str, external_ids: List[str]) -> DocumentFetchResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        body = {"external_ids": external_ids}
        resp = self._request_sync("POST", f"/documents/retriever/{source}/fetch", json_body=body)
        return DocumentFetchResponse(**resp.json())

    async def get_document_metadata(self, source: str, external_id: str) -> DocumentSchema:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        resp = await self._request_async("GET", f"/documents/{source}/{external_id}/metadata")
        return DocumentSchema(**resp.json())

    def get_document_metadata_sync(self, source: str, external_id: str) -> DocumentSchema:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        resp = self._request_sync("GET", f"/documents/{source}/{external_id}/metadata")
        return DocumentSchema(**resp.json())

    async def get_document_file(self, source: str, external_id: str) -> bytes:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        resp = await self._request_async("GET", f"/documents/{source}/{external_id}/file")
        return resp.content

    def get_document_file_sync(self, source: str, external_id: str) -> bytes:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        resp = self._request_sync("GET", f"/documents/{source}/{external_id}/file")
        return resp.content

    async def delete_document(self, source: str, external_id: str) -> DeleteResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        resp = await self._request_async("DELETE", f"/documents/{source}/{external_id}")
        return DeleteResponse(**resp.json())

    def delete_document_sync(self, source: str, external_id: str) -> DeleteResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        resp = self._request_sync("DELETE", f"/documents/{source}/{external_id}")
        return DeleteResponse(**resp.json())

    # ---------------------------
    # Tasks – extract, status, wait
    # ---------------------------
    async def extract_summaries(self, source: str, external_ids: List[str]) -> TaskResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        body = {"external_ids": external_ids}
        body = external_ids
        resp = await self._request_async("POST", f"/documents/retriever/{source}/summarize", json_body=body)
        return TaskResponse(**resp.json())

    def extract_summaries_sync(self, source: str, external_ids: List[str]) -> TaskResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        body = {"external_ids": external_ids}
        body = external_ids
        resp = self._request_sync("POST", f"/documents/retriever/{source}/summarize", json_body=body)
        return TaskResponse(**resp.json())

    async def extract_ocr(self, source: str, external_ids: List[str]) -> TaskResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        body = {"external_ids": external_ids}
        body = external_ids
        resp = await self._request_async("POST", f"/documents/retriever/{source}/extract", json_body=body)
        return TaskResponse(**resp.json())

    def extract_ocr_sync(self, source: str, external_ids: List[str]) -> TaskResponse:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        body = {"external_ids": external_ids}
        body = external_ids
        resp = self._request_sync("POST", f"/documents/retriever/{source}/extract", json_body=body)
        return TaskResponse(**resp.json())

    async def get_task_status(self, task_id: str) -> TaskStatus:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate(username, password) first.")
        resp = await self._request_async("GET", f"/tasks/{task_id}")
        return TaskStatus(**resp.json())

    def get_task_status_sync(self, task_id: str) -> TaskStatus:
        if not self.is_authenticated:
            raise AuthenticationError("Authentication required. Call authenticate_sync(username, password) first.")
        resp = self._request_sync("GET", f"/tasks/{task_id}")
        return TaskStatus(**resp.json())

    async def wait_for_task(self, task_id: str, timeout: Optional[int] = None, poll_interval: int = 5, max_retries: Optional[int] = None) -> TaskStatus:
        start = asyncio.get_event_loop().time()
        retry_count = 0
        
        while True:
            status = await self.get_task_status(task_id)
            if status.status in {"completed", "failed", "cancelled"}:
                if status.status == "failed":
                    raise TaskError(task_id=task_id, message=f"Task {task_id} failed: {status.error}",
                                    details={"status": status.dict()})
                return status
            
            # Check timeout
            if timeout and (asyncio.get_event_loop().time() - start) > timeout:
                raise TaskError(task_id=task_id, message=f"Task {task_id} timed out after {timeout} seconds")
            
            # Check max retries
            if max_retries is not None and retry_count >= max_retries:
                raise TaskError(task_id=task_id, message=f"Task {task_id} exceeded maximum retries ({max_retries})")
            
            retry_count += 1
            await asyncio.sleep(poll_interval)

    def wait_for_task_sync(self, task_id: str, timeout: Optional[int] = None, poll_interval: int = 5, max_retries: Optional[int] = None) -> TaskStatus:
        import time
        start = time.monotonic()
        retry_count = 0
        
        while True:
            status = self.get_task_status_sync(task_id)
            if status.status in {"completed", "failed", "cancelled"}:
                if status.status == "failed":
                    raise TaskError(task_id=task_id, message=f"Task {task_id} failed: {status.error}",
                                    details={"status": status.dict()})
                return status
            
            # Check timeout
            if timeout and (time.monotonic() - start) > timeout:
                raise TaskError(task_id=task_id, message=f"Task {task_id} timed out after {timeout} seconds")
            
            # Check max retries
            if max_retries is not None and retry_count >= max_retries:
                raise TaskError(task_id=task_id, message=f"Task {task_id} exceeded maximum retries ({max_retries})")
            
            retry_count += 1
            time.sleep(poll_interval)
