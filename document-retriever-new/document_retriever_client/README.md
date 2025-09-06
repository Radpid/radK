# Document Retriever API Client

A Python client library for interacting with the Document Retriever API. This client provides a convenient interface for authentication, document retrieval, and task management.

## Installation

```bash
pip install document-retriever-api-client
```

Or install from source:

```bash
git clone <repository-url>
cd api_client
pip install -e .
```

## Quick Start

```python
from document_retriever_client import DocumentRetrieverClient

# Create a client instance
client = DocumentRetrieverClient(
    base_url="http://localhost:8000",
    username="your_username",
    password="your_password"
)

# Authenticate
await client.authenticate()

# List documents from a source
documents = await client.list_documents("synedra", "patient_123")

# Fetch specific documents
documents = await client.fetch_documents("synedra", ["doc_id_1", "doc_id_2"])

# Extract summaries
task = await client.extract_summaries("synedra", ["doc_id_1", "doc_id_2"])

# Check task status
status = await client.get_task_status(task["task_id"])
```

## Features

- **Authentication**: LDAP-based authentication with JWT token management
- **Document Operations**: List, fetch, and manage documents from various sources
- **Task Management**: Submit and monitor background tasks for document processing
- **Async Support**: Full async/await support for all operations
- **Type Safety**: Built with Pydantic for type validation and IDE support
- **Error Handling**: Comprehensive error handling with detailed error messages

## API Reference

### Client Initialization

```python
client = DocumentRetrieverClient(
    base_url: str,
    username: str,
    password: str,
    timeout: int = 30,
    retries: int = 3
)
```

### Authentication

```python
# Authenticate and get token
await client.authenticate()

# Check if authenticated
if client.is_authenticated:
    print("Client is authenticated")
```

### Document Operations

#### List Documents
```python
documents = await client.list_documents(
    source: str,
    patient_id: str,
    query: Optional[dict] = None,
    limit: int = 50
)
```

#### Fetch Documents
```python
documents = await client.fetch_documents(
    source: str,
    external_ids: List[str]
)
```

#### Get Document Metadata
```python
metadata = await client.get_document_metadata(
    source: str,
    external_id: str
)
```

#### Get Document File
```python
file_content = await client.get_document_file(
    source: str,
    external_id: str
)
```

#### Delete Document
```python
result = await client.delete_document(
    source: str,
    external_id: str
)
```

### Task Operations

#### Extract Summaries
```python
task = await client.extract_summaries(
    source: str,
    external_ids: List[str]
)
```

#### Extract OCR
```python
task = await client.extract_ocr(
    source: str,
    external_ids: List[str]
)
```

#### Get Task Status
```python
status = await client.get_task_status(task_id: str)
```

### Health Checks

```python
# Check if API is live
live_status = await client.health_live()

# Check if API is ready
ready_status = await client.health_ready()
```

## Error Handling

The client raises specific exceptions for different error conditions:

```python
from document_retriever_client import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    TaskError
)

try:
    documents = await client.list_documents("synedra", "patient_123")
except AuthenticationError:
    print("Authentication failed")
except DocumentNotFoundError:
    print("Document not found")
except APIError as e:
    print(f"API error: {e}")
```

## Configuration

The client supports various configuration options:

```python
client = DocumentRetrieverClient(
    base_url="https://api.example.com",
    username="user",
    password="pass",
    timeout=60,  # Request timeout in seconds
    retries=5,   # Number of retry attempts
    verify_ssl=True,  # SSL verification
    headers={    # Additional headers
        "User-Agent": "MyApp/1.0"
    }
)
```

## Development

To set up the development environment:

```bash
# Clone the repository
git clone <repository-url>
cd api_client

# Install development dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black .
ruff check .

# Type checking
mypy .
```

## License

This project is licensed under the MIT License - see the LICENSE file for details.
