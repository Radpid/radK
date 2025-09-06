"""Deduplication service for preventing double ingestion."""

import hashlib
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

from document_retriever_api.db.models import Document, Chunk
from document_retriever_api.db.session import get_sync_db_session as get_db
from document_retriever_api.vectorstore.qdrant_client import QdrantVectorstore
from document_retriever_api.core.logging import get_logger
from document_retriever_api.core.config import settings

logger = get_logger(__name__)


class DeduplicationService:
    """Service for handling document and chunk deduplication."""
    
    def __init__(self, vectorstore: QdrantVectorstore):
        """
        Initialize the deduplication service.
        
        Args:
            vectorstore: Qdrant vectorstore instance
        """
        self.vectorstore = vectorstore
    
    def is_document_already_processed(
        self, 
        db: Session, 
        external_id: str, 
        source: str
    ) -> Tuple[bool, Optional[Document]]:
        """
        Check if a document is already successfully processed.
        
        Args:
            db: Database session
            external_id: External document ID
            source: Source
            
        Returns:
            Tuple of (is_processed, document_object)
        """
        try:
            # Look for document with this external_id in the collection
            # Use proper JSON operator for PostgreSQL
            document = db.query(Document).filter(
                Document.source == source,
                Document.external_id == external_id,
                #Document.status == "completed"
            ).first()
            
            if document:
                logger.info(f"Document with external_id {external_id} already processed in collection {source}")
                return True, document
            else:
                return False, None
                
        except Exception as e:
            logger.error(f"Error checking if document is already processed: {e}")
            return False, None
    
    def verify_chunks_in_vectorstore(
        self, 
        db: Session, 
        document_id: int, 
        source: str
    ) -> Tuple[bool, List[str]]:
        """
        Verify that all chunks for a document exist in the vectorstore.
        
        Args:
            db: Database session
            document_id: Document ID
            source: Source
            
        Returns:
            Tuple of (all_chunks_exist, missing_vector_ids)
        """
        try:
            # Get all chunks for this document
            chunks = db.query(Chunk).filter(
                Chunk.document_id == document_id
            ).all()
            
            if not chunks:
                logger.warning(f"No chunks found for document {document_id}")
                return False, []
            
            # Check if chunks exist in vectorstore
            missing_vector_ids = []
            for chunk in chunks:
                if chunk.vector_id:
                    # Check if point exists in Qdrant
                    if not self.vectorstore.check_point_exists(settings.qdrant_default_collection, chunk.vector_id):
                        missing_vector_ids.append(chunk.vector_id)
                        logger.warning(f"Chunk vector {chunk.vector_id} not found in vectorstore")
                else:
                    logger.warning(f"Chunk {chunk.id} has no vector_id")
                    missing_vector_ids.append(f"chunk_{chunk.id}")
            
            all_exist = len(missing_vector_ids) == 0
            
            if all_exist:
                logger.info(f"All {len(chunks)} chunks for document {document_id} exist in vectorstore")
            else:
                logger.warning(f"{len(missing_vector_ids)} chunks missing from vectorstore for document {document_id}")
            
            return all_exist, missing_vector_ids
            
        except Exception as e:
            logger.error(f"Error verifying chunks in vectorstore: {e}")
            return False, []
    
    def cleanup_orphaned_chunks(
        self, 
        db: Session, 
        document_id: int, 
        source: str
    ) -> bool:
        """
        Clean up chunks that exist in DB but not in vectorstore.
        
        Args:
            db: Database session
            document_id: Document ID
            source: Source
            
        Returns:
            True if cleanup successful
        """
        try:
            # Get all chunks for this document
            chunks = db.query(Chunk).filter(
                Chunk.document_id == document_id
            ).all()
            
            orphaned_chunks = []
            for chunk in chunks:
                if chunk.vector_id:
                    if not self.vectorstore.check_point_exists(settings.qdrant_default_collection, chunk.vector_id):
                        orphaned_chunks.append(chunk)
            
            # Delete orphaned chunks
            for chunk in orphaned_chunks:
                db.delete(chunk)
                logger.info(f"Deleted orphaned chunk {chunk.id} (vector_id: {chunk.vector_id})")
            
            if orphaned_chunks:
                db.commit()
                logger.info(f"Cleaned up {len(orphaned_chunks)} orphaned chunks for document {document_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error cleaning up orphaned chunks: {e}")
            db.rollback()
            return False
    
    def should_process_document(
        self, 
        db: Session, 
        external_id: str, 
        source: str
    ) -> Tuple[bool, Optional[Document], str]:
        """
        Determine if a document should be processed based on deduplication rules.
        
        Args:
            db: Database session
            external_id: External document ID
            source: Source
            
        Returns:
            Tuple of (should_process, existing_document, reason)
        """
        # Check if document is already processed
        is_processed, document = self.is_document_already_processed(db, external_id, source)
        
        if not is_processed:
            return True, None, "Document not previously processed"
        
        # Document exists, check if chunks are consistent
        chunks_exist, missing_vector_ids = self.verify_chunks_in_vectorstore(db, document.id, source)
        
        if chunks_exist:
            return False, document, "Document already processed with all chunks in vectorstore"
        else:
            # Document exists but chunks are missing from vectorstore
            logger.warning(f"Document {external_id} exists but {len(missing_vector_ids)} chunks missing from vectorstore")
            return True, document, f"Document exists but {len(missing_vector_ids)} chunks missing from vectorstore"
