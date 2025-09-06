#!/usr/bin/env python3
"""
Async context manager example for the Document Retriever API Client.

This example demonstrates how to use the client as an async context manager
for automatic resource cleanup.
"""

import asyncio
import sys
from pathlib import Path

# Add the parent directory to the path so we can import the client
sys.path.insert(0, str(Path(__file__).parent.parent))

from document_retriever_client import DocumentRetrieverClient


async def process_documents():
    """Process documents using async context manager."""
    
    # Configuration
    API_BASE_URL = "http://localhost:8000"
    USERNAME = "your_username"
    PASSWORD = "your_password"
    SOURCE = "synedra"
    PATIENT_ID = "patient_123"
    
    print("Async Context Manager Example")
    print("=" * 40)
    
    # Use the client as an async context manager
    async with DocumentRetrieverClient(
        base_url=API_BASE_URL,
        username=USERNAME,
        password=PASSWORD,
    ) as client:
        
        # Authenticate
        print("Authenticating...")
        token = await client.authenticate()
        print(f"Authenticated as: {token.user}")
        
        # Check health
        health = await client.health_ready()
        print(f"API ready: {health.status}")
        
        # List documents
        print(f"Listing documents from {SOURCE}...")
        documents = await client.list_documents(
            source=SOURCE,
            patient_id=PATIENT_ID,
            limit=5
        )
        
        print(f"Found {documents.total} documents")
        
        # Process each document
        for doc in documents.documents:
            print(f"\nProcessing document: {doc.external_id}")
            
            # Get metadata
            try:
                metadata = await client.get_document_metadata(SOURCE, doc.external_id)
                print(f"  Title: {metadata.title}")
                print(f"  File size: {metadata.file_size} bytes")
                print(f"  Status: {metadata.status}")
            except Exception as e:
                print(f"  Error getting metadata: {e}")
            
            # Submit extraction task
            try:
                task = await client.extract_summaries(SOURCE, [doc.external_id])
                print(f"  Submitted extraction task: {task.task_id}")
                
                # Wait for task completion
                final_status = await client.wait_for_task(task.task_id, timeout=60)
                print(f"  Task completed: {final_status.status}")
                
            except Exception as e:
                print(f"  Error with extraction task: {e}")
    
    # Client is automatically closed when exiting the context manager
    print("\nClient automatically closed.")


async def main():
    """Main function."""
    try:
        await process_documents()
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    asyncio.run(main())
