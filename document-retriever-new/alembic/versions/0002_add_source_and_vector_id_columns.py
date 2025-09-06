from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0002_add_source_vector_id"
down_revision = "0001_init_schema"
branch_labels = None
depends_on = None

def upgrade():
    # Add source column to chunks table
    op.add_column("chunks", sa.Column("source", sa.String(50), nullable=False, server_default=""))
    
    # Add vector_id column to chunks table
    op.add_column("chunks", sa.Column("vector_id", sa.String(100), nullable=False, server_default=""))
    
    # Create indexes for the new columns
    op.create_index("ix_chunks_source", "chunks", ["source"])
    op.create_index("ix_chunks_vector_id", "chunks", ["vector_id"])

def downgrade():
    # Drop indexes
    op.drop_index("ix_chunks_vector_id", table_name="chunks")
    op.drop_index("ix_chunks_source", table_name="chunks")
    
    # Drop columns
    op.drop_column("chunks", "vector_id")
    op.drop_column("chunks", "source")
