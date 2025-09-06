# Document Loading API

A production-ready FastAPI backend for document retrieval and ingestion with authentication, task management, and support for multiple document sources (Synedra, PACS, etc.).

## Features

- **Authentication**: JWT-based authentication with user management
- **Retriever Authentication**: Session-based authentication for document sources with parameters stored in JWT tokens
- **Document Retrieval**: Pluggable document retriever system supporting multiple sources
- **Task Management**: Long-running document ingestion tasks with Celery
- **Task Polling**: Real-time task status monitoring
- **Database**: PostgreSQL with async SQLAlchemy and Alembic migrations
- **Queue System**: Redis-based Celery broker for task processing
- **Docker**: Complete containerized setup with Docker Compose
- **Monitoring**: Health checks, structured logging, and request tracking

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ (for local development)

### Using Docker (Recommended)

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd document-retriever-api
   cp env.example .env
   # Edit .env with your configuration
   ```

2. **Start the services**:
   ```bash
   make up
   ```

3. **Run database migrations**:
   ```bash
   docker compose exec api alembic upgrade head
   ```

4. **Get an access token via LDAP**:
   ```bash
   curl -X POST http://localhost:6666/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"your_ldap_username","password":"your_ldap_password","role":"user"}'
   ```

5. **Login with retriever authentication (optional)**:
   ```bash
   curl -X POST http://localhost:6666/auth/login \
     -H "Content-Type: application/json" \
     -d '{
       "username":"your_ldap_username",
       "password":"your_ldap_password",
       "role":"user",
       "retriever_credentials": {
         "synedra": {
           "username": "synedra_user",
           "password": "synedra_password",
           "user_function": "RAD RDia - Standard Lesen"
         }
       }
     }'
   ```

6. **List documents from a retriever source**:
   ```bash
   curl -X GET "http://localhost:6666/documents/retriever/synedra/list?limit=10" \
     -H "Authorization: Bearer YOUR_TOKEN"
   ```

7. **Ingest a document**:
   ```bash
   curl -X POST http://localhost:6666/documents/ingest \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -d '{"source":"synedra","external_id":"demo-123"}'
   ```

8. **Check task status**:
   ```bash
   curl -X GET http://localhost:6666/documents/tasks/TASK_ID \
     -H "Authorization: Bearer YOUR_TOKEN"
   ```

### Local Development

1. **Install dependencies**:
   ```bash
   make install
   ```

2. **Setup environment**:
   ```bash
   make setup
   # Edit .env file
   ```

3. **Start services** (requires PostgreSQL and Redis):
   ```bash
   make up  # Start DB and Redis
   make migrate  # Run migrations
   make dev  # Start development server
   ```

## API Endpoints

### Authentication
- `POST /auth/login` - Login and get JWT token (with optional retriever credentials)
- `POST /auth/register` - Register new user
- `GET /auth/me` - Get current user info
- `POST /auth/create-superuser` - Create admin user

### Documents
- `POST /documents/ingest` - Start document ingestion
- `GET /documents/tasks/{task_id}` - Get task status
- `GET /documents/` - List documents from database (with pagination)
- `GET /documents/retriever/{source}/list` - List documents directly from retriever source
- `GET /documents/{id}` - Get document details
- `DELETE /documents/{id}` - Delete document
- `GET /documents/sources/list` - List available sources

### Synedra-specific Endpoints
- `POST /synedra/documents/{piz}/meta` - Get document metadata for a specific PIZ
- `POST /synedra/documents/{collection_name}/ingest/{piz}` - Ingest Synedra documents for a PIZ
- `GET /synedra/documents/{doc_id}/file` - Download original document file

### Health
- `GET /health/live` - Liveness check
- `GET /health/ready` - Readiness check

## Retriever Authentication

The API supports storing authentication parameters for document retrievers in JWT tokens. This allows users to authenticate once and then access multiple document sources without re-authenticating.

### Supported Authentication Methods

#### Synedra
- **Session-based authentication**: Uses username/password to create session cookies
- **API key authentication**: Falls back to API key if no credentials provided

#### PACS (planned)
- DICOM authentication parameters

### Usage Examples

#### Login with Retriever Credentials

```bash
curl -X POST http://localhost:6666/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "ldap_user",
    "password": "ldap_password",
    "retriever_credentials": {
      "synedra": {
        "username": "synedra_user",
        "password": "synedra_password",
        "user_function": "RAD RDia - Standard Lesen"
      }
    }
  }'
```

#### Access Retriever Sources

```bash
# List documents from Synedra using stored authentication
curl -X GET "http://localhost:6666/documents/retriever/synedra/list?limit=10" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

#### Python Client Example

```python
from examples.retriever_auth_example import RetrieverAuthClient

client = RetrieverAuthClient()

# Login with retriever credentials
client.login_with_retriever_auth(
    username="ldap_user",
    password="ldap_password",
    retriever_credentials={
        "synedra": {
            "username": "synedra_user",
            "password": "synedra_password",
            "user_function": "RAD RDia - Standard Lesen"
        }
    }
)

# List documents using stored authentication
documents = client.list_retriever_documents("synedra", limit=10)
```

### Synedra Integration

The API provides specialized endpoints for Synedra document management:

#### Get Document Metadata

```bash
curl -X POST "http://localhost:6666/synedra/documents/12345/meta" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "document_class_code_value": "Arztbriefe/Berichte - allg.",
    "document_created_when_start": "2023-01-01",
    "document_created_when_stop": "2024-01-01"
  }'
```

#### Ingest Documents

```bash
curl -X POST "http://localhost:6666/synedra/documents/patient_collection/ingest/12345" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "document_class_code_value": "Arztbriefe/Berichte - allg.",
    "doc_ids": ["doc1", "doc2"]
  }'
```

#### Download Document File

```bash
curl -X GET "http://localhost:6666/synedra/documents/doc123/file" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  --output document.pdf
```

#### Python Client Example

```python
from examples.synedra_example import SynedraAPIClient

client = SynedraAPIClient()

# Login with Synedra credentials
client.login(
    username="ldap_user",
    password="ldap_password",
    synedra_credentials={
        "username": "synedra_user",
        "password": "synedra_password",
        "user_function": "RAD RDia - Standard Lesen"
    }
)

# Get document metadata for a PIZ
documents = client.get_documents_meta("12345")

# Ingest documents into a collection
task_id = client.ingest_documents("patient_collection", "12345")

# Monitor task progress
status = client.get_task_status(task_id)

# Download a specific document
client.download_document_file("doc123", "document.pdf")
```

## Configuration

Key environment variables in `.env`:

```bash
# Database
DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/app

# Redis/Celery
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=${REDIS_URL}
CELERY_RESULT_BACKEND=${REDIS_URL}

# Authentication
JWT_SECRET=your-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Document Sources
SYNEDRA_BASE_URL=https://synedra.example/api
DOCUMENT_FOLDER=/tmp/synedra_documents
SYNEDRA_API_KEY=your-api-key
PACS_HOST=pacs.example
PACS_PORT=104
```

## Document Sources

The API supports multiple document retrieval backends:

### Synedra
- REST API-based document retrieval
- Session-based authentication with cookies
- API key fallback authentication
- Configurable via `SYNEDRA_BASE_URL` and `SYNEDRA_API_KEY`

### PACS
- DICOM-based medical imaging retrieval
- Configurable via `PACS_HOST`, `PACS_PORT`, and `PACS_AE_TITLE`

### Adding New Sources

1. Create a new retriever class in `app/services/retrieval/`
2. Inherit from `BaseDocumentRetriever`
3. Implement required methods: `list()`, `fetch()`, `authenticate()`
4. Add to the registry in `app/services/retrieval/__init__.py`

## Task Management

Document ingestion is handled asynchronously:

1. **Submit ingestion request** → Returns task ID
2. **Poll task status** → Monitor progress
3. **Retrieve completed document** → Access stored document

## Examples

See the `examples/` directory for complete usage examples:

- `api_client.py` - Basic API client
- `retriever_auth_example.py` - Retriever authentication examples
- `synedra_example.py` - Synedra integration examples

## Development

### Running Tests

```bash
make test
```

### Code Formatting

```bash
make format
```

### Linting

```bash
make lint
```

## License

[Add your license here]
