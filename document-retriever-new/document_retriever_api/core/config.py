from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    app_name: str = "document-retriever-api"
    env: str = "dev"
    log_level: str = "INFO"

    database_url: str = 'dummy'

    redis_url: str = 'dummy'
    celery_broker_url: str = 'dummy'
    celery_result_backend: str = 'dummy'

    jwt_secret: str = 'dumy'
    jwt_alg: str = "HS256"
    access_token_expire_minutes: int = 30

    s3_endpoint_url: Optional[str] = None
    s3_bucket: Optional[str] = None
    s3_access_key: Optional[str] = None
    s3_secret_key: Optional[str] = None
    s3_secure: bool = False

    use_mock_auth: bool = False
    mock_auth_allowed_users: Optional[str] = None  # Comma-separated list of allowed usernames for mock auth

    # LDAP Configuration
    ldap_server_uri: str = "ldap://localhost:389"
    ldap_base_dn: str = "dc=example,dc=com"
    ldap_user_dn_template: str = "uid={username},ou=people,{base_dn}"
    
    # Synedra Configuration
    synedra_base_url: Optional[str] = None
    document_folder: Optional[str] = "./documents"
    synedra_api_key: Optional[str] = None
    
    # PACS Configuration
    pacs_ae_title: Optional[str] = None
    pacs_host: Optional[str] = None
    pacs_port: Optional[int] = None
    
    # Qdrant Configuration
    qdrant_url: Optional[str] = None
    qdrant_api_key: Optional[str] = None
    qdrant_default_collection: Optional[str] = None
    embedding_language: str = "german"  # Language for BM25 and other language-specific embeddings


    # GCP Configuration for LLM services
    gemini_api_key: Optional[str] = None
    gcp_project: Optional[str] = "prj-pub-corp-rdia-gemini"
    gcp_location: Optional[str] = "europe-west4"
    gcp_credentials_path: Optional[str] = None
    
    # LLM Configuration
    llm_default_model: str = "gemini-2.5-flash"
    llm_default_temperature: float = 0.0
    llm_default_top_p: float = 0.8
    llm_default_top_k: int = 40
    llm_default_max_output_tokens: int = 8192
    embedding_model: str = "text-multilingual-embedding-002"

    prompt_dir: str = "app/llm/prompts"

    # FHIR Configuration
    fhir_base_url: Optional[str] = None
    fhir_username: Optional[str] = None
    fhir_password: Optional[str] = None

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", case_sensitive=False, extra="allow")


settings = Settings()  # importable singleton
