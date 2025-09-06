#!/usr/bin/env python3
"""
Basic usage example for the Document Retriever API Client.

This example demonstrates how to:
1. Create and authenticate a client
2. Check API health
3. List documents from a source
4. Fetch specific documents
5. Submit and monitor tasks
"""

import asyncio
import sys
from pathlib import Path

# Add the parent directory to the path so we can import the client
sys.path.insert(0, str(Path(__file__).parent.parent))

from document_retriever_client import DocumentRetrieverClient
from document_retriever_client.exceptions import (
    AuthenticationError,
    DocumentNotFoundError,
    APIError,
    TaskError,
)


async def main():
    """Main example function."""
    
    # Configuration - update these values for your API
    API_BASE_URL = "http://localhost:8000"
    USERNAME = "your_username"
    PASSWORD = "your_password"
    SOURCE = "synedra"  # Example source
    PATIENT_ID = "patient_123"  # Example patient ID
    
    print("Document Retriever API Client Example")
    print("=" * 50)
    
    # Create client
    client = DocumentRetrieverClient(
        base_url=API_BASE_URL,
        username=USERNAME,
        password=PASSWORD,
        timeout=30,
    )
    
    try:
        # Check API health
        print("\n1. Checking API health...")
        live_status = await client.health_live()
        print(f"   Live status: {live_status.status}")
        
        ready_status = await client.health_ready()
        print(f"   Ready status: {ready_status.status}")
        print(f"   Database: {ready_status.database}")
        
        # Authenticate
        print("\n2. Authenticating...")
        token = await client.authenticate()
        print(f"   Authenticated as: {token.user}")
        print(f"   Role: {token.role}")
        
        # List documents
        print(f"\n3. Listing documents from {SOURCE} for patient {PATIENT_ID}...")
        documents = await client.list_documents(
            source=SOURCE,
            patient_id=PATIENT_ID,
            limit=10
        )
        print(f"   Found {documents.total} documents")
        
        if documents.documents:
            print("   Sample documents:")
            for i, doc in enumerate(documents.documents[:3]):
                print(f"     {i+1}. ID: {doc.external_id}")
                print(f"        Has content: {doc.has_content}")
                if doc.metadata:
                    print(f"        Metadata keys: {list(doc.metadata.keys())}")
        
        # Fetch specific documents (if we have any)
        if documents.documents:
            print(f"\n4. Fetching {min(2, len(documents.documents))} documents...")
            doc_ids = [doc.external_id for doc in documents.documents[:2]]
            
            fetch_result = await client.fetch_documents(SOURCE, doc_ids)
            print(f"   Requested: {fetch_result.total_requested}")
            print(f"   Retrieved: {fetch_result.total_retrieved}")
            print(f"   Successful: {fetch_result.successful}")
            
            for doc in fetch_result.documents:
                print(f"     - {doc['external_id']}: {doc['content_available']}")
        
        # Submit a task (example with the first document if available)
        if documents.documents:
            print(f"\n5. Submitting summary extraction task...")
            doc_id = documents.documents[0].external_id
            
            task = await client.extract_summaries(SOURCE, [doc_id])
            print(f"   Task ID: {task.task_id}")
            print(f"   Message: {task.message}")
            print(f"   Documents: {task.total_documents}")
            
            # Monitor task status
            print(f"\n6. Monitoring task status...")
            for i in range(5):  # Check status 5 times
                status = await client.get_task_status(task.task_id)
                print(f"   Status {i+1}: {status.status}")
                
                if status.status in ["completed", "failed", "cancelled"]:
                    if status.status == "completed":
                        print(f"   Task completed successfully!")
                        if status.result:
                            print(f"   Results: {status.result}")
                    else:
                        print(f"   Task failed: {status.error}")
                    break
                
                await asyncio.sleep(2)  # Wait 2 seconds between checks
        
        print("\nExample completed successfully!")
        
    except AuthenticationError as e:
        print(f"Authentication failed: {e}")
    except DocumentNotFoundError as e:
        print(f"Document not found: {e}")
    except APIError as e:
        print(f"API error: {e}")
    except TaskError as e:
        print(f"Task error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
    
    finally:
        # Clean up
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
