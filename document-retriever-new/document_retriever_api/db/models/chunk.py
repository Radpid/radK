from sqlalchemy import String, Integer, Text, ForeignKey, JSON, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from document_retriever_api.db.base import Base
from pgvector.sqlalchemy import Vector


class Chunk(Base):
    __tablename__ = "chunks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    chunk_sequence_index: Mapped[int] = mapped_column(Integer, nullable=False, index=True, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_metadata: Mapped[dict | None] = mapped_column(JSON)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    embedding: Mapped[list[float] | None] = mapped_column(Vector(768))
    vector_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    
    # Relationship to document
    document: Mapped["Document"] = relationship("Document", back_populates="chunks")
    
    def to_dict(self) -> dict:
        """Convert chunk model to dictionary."""
        return {
            "id": self.id,
            "source": self.source,
            "document_id": self.document_id,
            "patient_id": self.patient_id,
            "chunk_sequence_index": self.chunk_sequence_index,
            "content": self.content,
            "chunk_metadata": self.chunk_metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "vector_id": self.vector_id
        }
