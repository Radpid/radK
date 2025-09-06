from sqlalchemy import String, Integer, DateTime, func, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from document_retriever_api.db.base import Base


class Document(Base):
    __tablename__ = "documents"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    title: Mapped[str | None] = mapped_column(String(500))
    title_long: Mapped[str | None] = mapped_column(Text)
    date: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[dict | None] = mapped_column(JSON, default=dict)
    document_metadata: Mapped[dict | None] = mapped_column(JSON)
    retriever_metadata: Mapped[dict | None] = mapped_column(JSON)
    content: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[dict | None] = mapped_column(JSON)
    file_path: Mapped[str | None] = mapped_column(String(500))
    file_size: Mapped[int | None] = mapped_column(Integer)
    checksum: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationship to chunks
    chunks: Mapped[list["Chunk"]] = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        """Convert document model to dictionary for strategy processing."""
        return {
            key: getattr(self, key, None)
            for key in self.__table__.columns.keys()
        }
    
    def update_status(self, task_name: str, status_value: str) -> None:
        """Safely update status for a specific task without overwriting other task statuses."""
        if self.status is None:
            self.status = {}
        else:
            # Create a copy to avoid modifying the original
            self.status = self.status.copy()
        self.status[task_name] = status_value
