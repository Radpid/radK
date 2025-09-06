# Installation Guide

This guide explains how to install and use the Document Retriever API Client.

## Prerequisites

- Python 3.8 or higher
- pip (Python package installer)

## Installation Options

### Option 1: Install from Source (Recommended for Development)

1. Clone the repository:
```bash
git clone <repository-url>
cd api_client
```

2. Install the package:
```bash
# For regular installation
pip install -e .

# For development installation (includes test dependencies)
pip install -e ".[dev]"
```

### Option 2: Using the Installation Script

```bash
# Regular installation
./install.sh

# Development installation
./install.sh --dev
```

### Option 3: Using Make

```bash
# Install with development dependencies
make install-dev

# Run all checks and tests
make all
```

## Quick Start

```python
import asyncio
from document_retriever_client import DocumentRetrieverClient

async def main():
    # Create client
    client = DocumentRetrieverClient(
        base_url="http://localhost:8000",
        username="your_username",
        password="your_password"
    )
    
    # Authenticate
    await client.authenticate()
    
    # List documents
    documents = await client.list_documents("synedra", "patient_123")
    print(f"Found {documents.total} documents")
    
    # Close client
    await client.close()

# Run the example
asyncio.run(main())
```

## Using Async Context Manager

```python
import asyncio
from document_retriever_client import DocumentRetrieverClient

async def main():
    async with DocumentRetrieverClient(
        base_url="http://localhost:8000",
        username="your_username",
        password="your_password"
    ) as client:
        # Client is automatically authenticated and closed
        documents = await client.list_documents("synedra", "patient_123")
        print(f"Found {documents.total} documents")

asyncio.run(main())
```

## Configuration

The client supports various configuration options:

```python
client = DocumentRetrieverClient(
    base_url="https://api.example.com",
    username="user",
    password="pass",
    timeout=60,           # Request timeout in seconds
    retries=5,            # Number of retry attempts
    verify_ssl=True,      # SSL verification
    headers={             # Additional headers
        "User-Agent": "MyApp/1.0"
    }
)
```

## Available Methods

### Authentication
- `authenticate()` - Authenticate with the API

### Health Checks
- `health_live()` - Check if API is live
- `health_ready()` - Check if API is ready

### Document Operations
- `list_documents(source, patient_id, query=None, limit=50)` - List documents
- `fetch_documents(source, external_ids)` - Fetch documents by IDs
- `get_document_metadata(source, external_id)` - Get document metadata
- `get_document_file(source, external_id)` - Get document file content
- `delete_document(source, external_id)` - Delete a document

### Task Operations
- `extract_summaries(source, external_ids)` - Extract summaries
- `extract_ocr(source, external_ids)` - Extract OCR
- `get_task_status(task_id)` - Get task status
- `wait_for_task(task_id, timeout=None, poll_interval=5)` - Wait for task completion

## Error Handling

The client provides specific exceptions for different error conditions:

```python
from document_retriever_client import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    TaskError,
    ValidationError,
    ConnectionError,
    TimeoutError,
)

try:
    documents = await client.list_documents("synedra", "patient_123")
except AuthenticationError:
    print("Authentication failed")
except DocumentNotFoundError:
    print("Document not found")
except APIError as e:
    print(f"API error: {e}")
except ConnectionError:
    print("Connection failed")
except TimeoutError:
    print("Request timed out")
```

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_client.py
```

### Code Quality

```bash
# Format code
make format

# Run linting
make lint

# Type checking
make type-check

# Run all checks
make all
```

### Building Distribution

```bash
# Build package
make build

# Install from built package
make install-from-dist
```

## Examples

See the `examples/` directory for complete usage examples:

- `basic_usage.py` - Basic client usage
- `async_context_manager.py` - Using async context manager

## Troubleshooting

### Common Issues

1. **Import Error**: Make sure the package is installed correctly
   ```bash
   pip install -e .
   ```

2. **Authentication Error**: Check your username and password
   ```python
   # Verify credentials
   await client.authenticate()
   ```

3. **Connection Error**: Check the API base URL and network connectivity
   ```python
   # Test connection
   await client.health_live()
   ```

4. **Timeout Error**: Increase the timeout value
   ```python
   client = DocumentRetrieverClient(
       base_url="http://localhost:8000",
       username="user",
       password="pass",
       timeout=120  # 2 minutes
   )
   ```

### Getting Help

- Check the README.md for detailed documentation
- Run the examples in the `examples/` directory
- Check the test files for usage patterns
- Ensure your API server is running and accessible
