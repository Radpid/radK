from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0001_init_schema"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # --- Extensions ---
    # ParadeDB BM25 (pg_search), vectors, trigram, and unaccent for umlauts/accents
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_search;")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent;")

    # --- users table ---
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), unique=True, nullable=False),
        sa.Column("email", sa.String(100), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_superuser", sa.Boolean, default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    # BTREE indexes for users
    op.create_index("ix_users_username", "users", ["username"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_id", "users", ["id"])

    # --- documents table ---
    op.create_table(
        "documents",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("patient_id", sa.String(255), nullable=False),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("title_long", sa.Text, nullable=True),
        sa.Column("date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.JSON, server_default=sa.text("'{}'::json")),
        sa.Column("document_metadata", sa.JSON, server_default=sa.text("'{}'::json")),
        sa.Column("retriever_metadata", sa.JSON, server_default=sa.text("'{}'::json")),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("summary", sa.Text, nullable=True),
        sa.Column("tags", sa.JSON, server_default=sa.text("'{}'::json")),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("file_size", sa.Integer, nullable=True),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    # BTREE indexes / constraints
    op.create_index("ix_documents_source", "documents", ["source"])
    op.create_index("ix_documents_external_id", "documents", ["external_id"])
    op.create_index("ix_documents_patient_id", "documents", ["patient_id"])
    op.create_index("ix_documents_id", "documents", ["id"])
    op.create_index("uq_documents_source_external_patient",
                    "documents", ["source", "external_id", "patient_id"], unique=True)

    # (Optional) GIN trigram on title for typeahead
    op.execute("""
        CREATE INDEX IF NOT EXISTS documents_title_trgm_gin
        ON documents USING gin (title gin_trgm_ops);
    """)

    # --- chunks table ---
    # Create chunks table with vector type directly
    op.execute("""
        CREATE TABLE chunks (
            id SERIAL PRIMARY KEY,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            patient_id VARCHAR(255) NOT NULL,
            chunk_sequence_index INTEGER NOT NULL DEFAULT 0,
            content TEXT NOT NULL,
            chunk_metadata JSON DEFAULT '{}'::json,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            embedding vector(768)
        );
    """)

    # Helpful BTREE indexes
    op.create_index("ix_chunks_document_id", "chunks", ["document_id"])
    op.create_index("ix_chunks_patient_id", "chunks", ["patient_id"])
    op.create_index("ix_chunks_chunk_sequence_index", "chunks", ["chunk_sequence_index"])
    op.create_index("ix_chunks_id", "chunks", ["id"])
    op.execute("CREATE INDEX IF NOT EXISTS chunks_patient_doc_idx ON chunks (patient_id, document_id);")

    # HNSW index for ANN (cosine) using ParadeDB vector extension
    op.execute("""
        CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
        ON chunks USING hnsw (embedding vector_cosine_ops)
        WITH (m = 24, ef_construction = 100);
    """)

    # Trigram GIN index for fuzzy text on chunk content
    op.execute("""
        CREATE INDEX IF NOT EXISTS chunks_content_trgm_gin
        ON chunks USING gin (content gin_trgm_ops);
    """)

    # ParadeDB BM25 index on chunk content - commented out for now
    # op.execute("""
    #     CREATE INDEX chunks_bm25_idx ON chunks
    #     USING bm25 (content)
    #     WITH (key_field='id');
    # """)

    # Optional: trigger to maintain updated_at on documents
    op.execute("""
    CREATE OR REPLACE FUNCTION set_updated_at()
    RETURNS TRIGGER AS $$
    BEGIN
      NEW.updated_at = now();
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    """)
    op.execute("""
    CREATE TRIGGER documents_set_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
    """)

    # Trigger to maintain updated_at on chunks
    op.execute("""
    CREATE OR REPLACE FUNCTION set_chunks_updated_at()
    RETURNS TRIGGER AS $$
    BEGIN
      NEW.updated_at = now();
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    """)
    op.execute("""
    CREATE TRIGGER chunks_set_updated_at
    BEFORE UPDATE ON chunks
    FOR EACH ROW EXECUTE FUNCTION set_chunks_updated_at();
    """)

    # Trigger to maintain updated_at on users
    op.execute("""
    CREATE OR REPLACE FUNCTION set_users_updated_at()
    RETURNS TRIGGER AS $$
    BEGIN
      NEW.updated_at = now();
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    """)
    op.execute("""
    CREATE TRIGGER users_set_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_users_updated_at();
    """)

def downgrade():
    # Drop BM25 index
    op.execute("DROP INDEX IF EXISTS chunks_bm25_idx;")
    # Drop secondary indexes
    op.execute("DROP INDEX IF EXISTS chunks_content_trgm_gin;")
    op.execute("DROP INDEX IF EXISTS chunks_embedding_hnsw;")
    op.execute("DROP INDEX IF EXISTS chunks_patient_doc_idx;")
    op.drop_index("ix_chunks_chunk_sequence_index", table_name="chunks")
    op.drop_index("ix_chunks_patient_id", table_name="chunks")
    op.drop_index("ix_chunks_document_id", table_name="chunks")
    op.drop_index("ix_chunks_id", table_name="chunks")
    op.drop_table("chunks")

    # Drop users table
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")

    op.execute("DROP INDEX IF EXISTS documents_title_trgm_gin;")
    op.drop_index("uq_documents_source_external_patient", table_name="documents")
    op.drop_index("ix_documents_patient_id", table_name="documents")
    op.drop_index("ix_documents_external_id", table_name="documents")
    op.drop_index("ix_documents_source", table_name="documents")
    op.drop_index("ix_documents_id", table_name="documents")
    op.execute("DROP TRIGGER IF EXISTS documents_set_updated_at ON documents;")
    op.execute("DROP TRIGGER IF EXISTS chunks_set_updated_at ON chunks;")
    op.execute("DROP TRIGGER IF EXISTS users_set_updated_at ON users;")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at;")
    op.execute("DROP FUNCTION IF EXISTS set_chunks_updated_at;")
    op.execute("DROP FUNCTION IF EXISTS set_users_updated_at;")
    op.drop_table("documents")
    # (Keep extensions installed—other objects could rely on them)
