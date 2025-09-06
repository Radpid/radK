from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class ChunkBase(BaseModel):
    source: str
    vector_id: str
    document_id: int
    patient_id: str
    chunk_sequence_index: int
    content: str
    chunk_metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        """Convert chunk model to dictionary."""
        return {
            "source": self.source,
            "vector_id": self.vector_id,
            "document_id": self.document_id,
            "patient_id": self.patient_id,
            "chunk_sequence_index": self.chunk_sequence_index,
            "content": self.content,
            "chunk_metadata": self.chunk_metadata
        }


class ChunkCreate(ChunkBase):
    pass


class ChunkUpdate(BaseModel):
    content: Optional[str] = None
    chunk_metadata: Optional[Dict[str, Any]] = None
    embedding: Optional[List[float]] = None


class ChunkInDB(ChunkBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    embedding: Optional[List[float]] = None

    model_config = {"from_attributes": True}


class Chunk(ChunkInDB):
    pass


class ChunkList(BaseModel):
    chunks: list[Chunk]
    total: int
    page: int
    size: int
    pages: int
