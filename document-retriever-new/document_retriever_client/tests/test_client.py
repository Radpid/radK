"""
Tests for the Document Retriever API Client.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import Response, HTTPStatusError

from document_retriever_client import DocumentRetrieverClient
from document_retriever_client.exceptions import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    ValidationError,
)
from document_retriever_client.models import (
    TokenResponse,
    HealthResponse,
    DocumentListResponse,
    TaskResponse,
    TaskStatus,
)


class TestDocumentRetrieverClient:
    """Test cases for DocumentRetrieverClient."""
    
    @pytest.fixture
    def client(self):
        """Create a test client instance."""
        return DocumentRetrieverClient(
            base_url="http://localhost:8000",
            username="test_user",
            password="test_pass",
        )
    
    @pytest.fixture
    def mock_response(self):
        """Create a mock HTTP response."""
        response = MagicMock(spec=Response)
        response.status_code = 200
        response.json.return_value = {"status": "ok"}
        return response
    
    def test_client_initialization(self):
        """Test client initialization."""
        client = DocumentRetrieverClient(
            base_url="http://localhost:8000",
            username="test_user",
            password="test_pass",
            timeout=60,
            retries=5,
        )
        
        assert client.config.base_url == "http://localhost:8000"
        assert client.config.username == "test_user"
        assert client.config.password == "test_pass"
        assert client.config.timeout == 60
        assert client.config.retries == 5
        assert not client.is_authenticated
    
    def test_invalid_base_url(self):
        """Test that invalid base URL raises validation error."""
        with pytest.raises(ValidationError):
            DocumentRetrieverClient(
                base_url="invalid_url",
                username="test_user",
                password="test_pass",
            )
    
    def test_invalid_timeout(self):
        """Test that invalid timeout raises validation error."""
        with pytest.raises(ValidationError):
            DocumentRetrieverClient(
                base_url="http://localhost:8000",
                username="test_user",
                password="test_pass",
                timeout=0,
            )
    
    @pytest.mark.asyncio
    async def test_authenticate_success(self, client, mock_response):
        """Test successful authentication."""
        mock_response.json.return_value = {
            "access_token": "test_token",
            "token_type": "bearer",
            "user": "test_user",
            "role": "user",
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            token = await client.authenticate()
            
            assert isinstance(token, TokenResponse)
            assert token.access_token == "test_token"
            assert token.user == "test_user"
            assert client.is_authenticated
    
    @pytest.mark.asyncio
    async def test_authenticate_failure(self, client):
        """Test authentication failure."""
        mock_response = MagicMock(spec=Response)
        mock_response.status_code = 401
        mock_response.json.return_value = {"detail": "Invalid credentials"}
        
        with patch.object(client, '_make_request', return_value=mock_response):
            with pytest.raises(AuthenticationError):
                await client.authenticate()
    
    @pytest.mark.asyncio
    async def test_health_live(self, client, mock_response):
        """Test health live endpoint."""
        mock_response.json.return_value = {
            "status": "ok",
            "service": "document-retriever-api",
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            health = await client.health_live()
            
            assert isinstance(health, HealthResponse)
            assert health.status == "ok"
            assert health.service == "document-retriever-api"
    
    @pytest.mark.asyncio
    async def test_health_ready(self, client, mock_response):
        """Test health ready endpoint."""
        mock_response.json.return_value = {
            "status": "ok",
            "database": "connected",
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            health = await client.health_ready()
            
            assert isinstance(health, HealthResponse)
            assert health.status == "ok"
            assert health.database == "connected"
    
    @pytest.mark.asyncio
    async def test_list_documents(self, client, mock_response):
        """Test list documents endpoint."""
        mock_response.json.return_value = {
            "source": "synedra",
            "documents": [
                {
                    "external_id": "doc1",
                    "metadata": {"title": "Test Doc"},
                    "has_content": True,
                }
            ],
            "total": 1,
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            # Mock authentication
            client._is_authenticated = True
            client._access_token = "test_token"
            
            documents = await client.list_documents("synedra", "patient_123")
            
            assert isinstance(documents, DocumentListResponse)
            assert documents.source == "synedra"
            assert documents.total == 1
            assert len(documents.documents) == 1
            assert documents.documents[0].external_id == "doc1"
    
    @pytest.mark.asyncio
    async def test_get_task_status(self, client, mock_response):
        """Test get task status endpoint."""
        mock_response.json.return_value = {
            "task_id": "task_123",
            "status": "completed",
            "result": {"processed": 5},
            "error": None,
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            # Mock authentication
            client._is_authenticated = True
            client._access_token = "test_token"
            
            status = await client.get_task_status("task_123")
            
            assert isinstance(status, TaskStatus)
            assert status.task_id == "task_123"
            assert status.status == "completed"
            assert status.result == {"processed": 5}
    
    @pytest.mark.asyncio
    async def test_extract_summaries(self, client, mock_response):
        """Test extract summaries endpoint."""
        mock_response.json.return_value = {
            "message": "Started batch extraction",
            "task_id": "task_123",
            "total_documents": 2,
        }
        
        with patch.object(client, '_make_request', return_value=mock_response):
            # Mock authentication
            client._is_authenticated = True
            client._access_token = "test_token"
            
            task = await client.extract_summaries("synedra", ["doc1", "doc2"])
            
            assert isinstance(task, TaskResponse)
            assert task.task_id == "task_123"
            assert task.total_documents == 2
    
    @pytest.mark.asyncio
    async def test_async_context_manager(self):
        """Test async context manager functionality."""
        client = DocumentRetrieverClient(
            base_url="http://localhost:8000",
            username="test_user",
            password="test_pass",
        )
        
        async with client as ctx_client:
            assert ctx_client is client
            assert client._client is not None
        
        # Client should be closed after context manager
        assert client._client is None
    
    @pytest.mark.asyncio
    async def test_connection_error(self, client):
        """Test connection error handling."""
        with patch.object(client, '_make_request', side_effect=Exception("Connection failed")):
            with pytest.raises(Exception):
                await client.health_live()
    
    @pytest.mark.asyncio
    async def test_document_not_found(self, client):
        """Test document not found error handling."""
        mock_response = MagicMock(spec=Response)
        mock_response.status_code = 404
        mock_response.json.return_value = {"detail": "Document not found"}
        
        with patch.object(client, '_make_request', return_value=mock_response):
            with pytest.raises(DocumentNotFoundError):
                await client.get_document_metadata("synedra", "nonexistent")


if __name__ == "__main__":
    pytest.main([__file__])
