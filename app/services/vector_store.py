"""
Vector store service using ChromaDB for storing and retrieving embeddings.
Provides persistent storage and efficient similarity search.
"""
from typing import List, Dict, Any, Optional
from pathlib import Path
import chromadb
from chromadb.config import Settings


class VectorStore:
    """Manage vector embeddings using ChromaDB"""

    def __init__(self, persist_directory: str = "./vector_db"):
        """
        Initialize ChromaDB vector store.

        Args:
            persist_directory: Directory to store the database
        """
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        # Initialize ChromaDB client with persistence
        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory)
        )

        print(f"✓ ChromaDB initialized at: {self.persist_directory}")

    def create_collection(self, collection_name: str, metadata: Optional[Dict] = None) -> Any:
        """
        Create a new collection (or get existing one).

        Args:
            collection_name: Name of the collection
            metadata: Optional metadata for the collection

        Returns:
            ChromaDB collection object
        """
        try:
            # Try to get existing collection first
            collection = self.client.get_collection(name=collection_name)
            print(f"✓ Retrieved existing collection: {collection_name}")
            return collection
        except:
            # Create new collection if it doesn't exist
            # ChromaDB requires metadata to be None (not empty dict) if not provided
            if metadata:
                collection = self.client.create_collection(
                    name=collection_name,
                    metadata=metadata
                )
            else:
                collection = self.client.create_collection(
                    name=collection_name
                )
            print(f"✓ Created new collection: {collection_name}")
            return collection

    def delete_collection(self, collection_name: str):
        """Delete a collection"""
        try:
            self.client.delete_collection(name=collection_name)
            print(f"✓ Deleted collection: {collection_name}")
        except Exception as e:
            print(f"⚠ Could not delete collection {collection_name}: {e}")

    def list_collections(self) -> List[str]:
        """List all collection names"""
        collections = self.client.list_collections()
        return [col.name for col in collections]

    def add_documents(self, collection_name: str, documents: List[str],
                     embeddings: List[List[float]], metadatas: Optional[List[Dict]] = None,
                     ids: Optional[List[str]] = None) -> int:
        """
        Add documents with embeddings to a collection.

        Args:
            collection_name: Name of the collection
            documents: List of document texts
            embeddings: List of embedding vectors
            metadatas: Optional list of metadata dicts
            ids: Optional list of document IDs (auto-generated if not provided)

        Returns:
            Number of documents added
        """
        collection = self.create_collection(collection_name)

        # Generate IDs if not provided
        if ids is None:
            existing_count = collection.count()
            ids = [f"doc_{existing_count + i}" for i in range(len(documents))]

        # Add to collection
        collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )

        return len(documents)

    def add_chunks(self, collection_name: str, chunks: List[Dict]) -> int:
        """
        Add chunks from document processor (with embeddings).
        Handles large batches by splitting them into smaller batches.

        Args:
            collection_name: Name of the collection
            chunks: List of chunk dictionaries with 'text', 'embedding', and optional metadata

        Returns:
            Number of chunks added
        """
        if not chunks:
            return 0

        # ChromaDB has a max batch size limit (typically ~5000)
        # Split into smaller batches to avoid errors
        MAX_BATCH_SIZE = 5000
        total_added = 0

        collection = self.create_collection(collection_name)
        existing_count = collection.count()

        # Process chunks in batches
        for batch_start in range(0, len(chunks), MAX_BATCH_SIZE):
            batch_end = min(batch_start + MAX_BATCH_SIZE, len(chunks))
            batch_chunks = chunks[batch_start:batch_end]

            # Extract data from chunks
            documents = [chunk['text'] for chunk in batch_chunks]
            embeddings = [chunk['embedding'] for chunk in batch_chunks]

            # Build metadata
            metadatas = []
            for chunk in batch_chunks:
                metadata = {
                    'chunk_index': chunk.get('chunk_index', 0),
                    'char_count': chunk.get('char_count', len(chunk['text'])),
                }
                # Add any additional metadata
                if 'metadata' in chunk:
                    metadata.update(chunk['metadata'])
                metadatas.append(metadata)

            # Generate IDs for this batch
            batch_offset = existing_count + batch_start
            ids = [f"{collection_name}_chunk_{batch_offset + i}" for i in range(len(batch_chunks))]

            # Add this batch
            batch_added = self.add_documents(collection_name, documents, embeddings, metadatas, ids)
            total_added += batch_added

            if len(chunks) > MAX_BATCH_SIZE:
                print(f"     Added batch {batch_start + 1}-{batch_end} ({batch_added} chunks)")

        return total_added

    def query(self, collection_name: str, query_embedding: List[float],
             n_results: int = 5, where: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Query the collection for similar documents.

        Args:
            collection_name: Name of the collection
            query_embedding: Query embedding vector
            n_results: Number of results to return
            where: Optional metadata filter (e.g., {"chunk_index": {"$gt": 5}})

        Returns:
            Dictionary with 'ids', 'documents', 'metadatas', 'distances'
        """
        try:
            collection = self.client.get_collection(name=collection_name)
        except:
            raise ValueError(f"Collection '{collection_name}' not found")

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where
        )

        # Flatten results (query returns nested lists)
        return {
            'ids': results['ids'][0] if results['ids'] else [],
            'documents': results['documents'][0] if results['documents'] else [],
            'metadatas': results['metadatas'][0] if results['metadatas'] else [],
            'distances': results['distances'][0] if results['distances'] else []
        }

    def get_by_id(self, collection_name: str, ids: List[str]) -> Dict[str, Any]:
        """
        Get documents by their IDs.

        Args:
            collection_name: Name of the collection
            ids: List of document IDs

        Returns:
            Dictionary with document data
        """
        collection = self.client.get_collection(name=collection_name)

        results = collection.get(ids=ids)

        return {
            'ids': results['ids'],
            'documents': results['documents'],
            'metadatas': results['metadatas']
        }

    def get_all_documents(self, collection_name: str) -> Dict[str, Any]:
        """
        Get ALL documents from a collection (no similarity search).

        Args:
            collection_name: Name of the collection

        Returns:
            Dictionary with all documents, ids, and metadatas
        """
        try:
            collection = self.client.get_collection(name=collection_name)
            results = collection.get()

            return {
                'ids': results['ids'],
                'documents': results['documents'],
                'metadatas': results['metadatas']
            }
        except:
            raise ValueError(f"Collection '{collection_name}' not found")

    def get_collection_info(self, collection_name: str) -> Dict[str, Any]:
        """
        Get information about a collection.

        Args:
            collection_name: Name of the collection

        Returns:
            Dictionary with collection info
        """
        try:
            collection = self.client.get_collection(name=collection_name)
            return {
                'name': collection_name,
                'count': collection.count(),
                'metadata': collection.metadata
            }
        except:
            return {'error': f"Collection '{collection_name}' not found"}

    def delete_documents(self, collection_name: str, ids: List[str]):
        """Delete specific documents from a collection"""
        collection = self.client.get_collection(name=collection_name)
        collection.delete(ids=ids)
        print(f"✓ Deleted {len(ids)} documents from {collection_name}")


