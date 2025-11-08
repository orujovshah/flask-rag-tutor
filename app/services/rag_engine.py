"""
RAG (Retrieval Augmented Generation) Engine.
Combines document processing, embeddings, vector search, and LLM generation.
"""
from typing import List, Dict, Any, Optional
import requests
import json
from pathlib import Path

from app.services.document_processor import DocumentProcessor
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore


class RAGEngine:
    """Complete RAG pipeline for question answering over documents"""

    def __init__(self,
                 vector_db_path: str = "./vector_db",
                 embedding_model: str = "all-MiniLM-L6-v2",
                 chunk_size: int = 1000,
                 chunk_overlap: int = 200,
                 ollama_base_url: str = "http://localhost:11434",
                 llm_model: str = "llama2"):
        """
        Initialize RAG engine.

        Args:
            vector_db_path: Path to vector database
            embedding_model: Sentence transformer model name
            chunk_size: Size of text chunks
            chunk_overlap: Overlap between chunks
            ollama_base_url: Ollama server URL
            llm_model: Ollama model name (llama2, mistral, etc.)
        """
        self.document_processor = DocumentProcessor(chunk_size, chunk_overlap)
        self.embedding_service = EmbeddingService(embedding_model)
        self.vector_store = VectorStore(vector_db_path)

        self.ollama_base_url = ollama_base_url.rstrip('/')
        self.llm_model = llm_model

        print("✓ RAG Engine initialized")

    def process_document(self, file_path: str, file_type: str, collection_name: str) -> Dict[str, Any]:
        """
        Process a document: extract, chunk, embed, and store.

        Args:
            file_path: Path to document file
            file_type: File extension (pdf, txt, md, docx)
            collection_name: Name for the vector collection

        Returns:
            Dictionary with processing results
        """
        print(f"\n📄 Processing document: {Path(file_path).name}")

        # Step 1: Extract and chunk text
        print("  1️⃣ Extracting and chunking text...")
        result = self.document_processor.process_document(file_path, file_type)
        chunks = result['chunks']
        print(f"     ✓ Created {len(chunks)} chunks")

        # Step 2: Generate embeddings
        print("  2️⃣ Generating embeddings...")
        chunks_with_embeddings = self.embedding_service.embed_chunks(chunks)
        print(f"     ✓ Generated embeddings for {len(chunks_with_embeddings)} chunks")

        # Step 3: Store in vector database
        print("  3️⃣ Storing in vector database...")
        count = self.vector_store.add_chunks(collection_name, chunks_with_embeddings)
        print(f"     ✓ Stored {count} chunks in collection '{collection_name}'")

        return {
            'collection_name': collection_name,
            'total_chunks': count,
            'metadata': result['metadata']
        }

    def retrieve(self, query: str, collection_name: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieve relevant chunks for a query.

        Args:
            query: Query text
            collection_name: Collection to search
            top_k: Number of results to return

        Returns:
            List of relevant chunks with metadata
        """
        # Generate query embedding
        query_embedding = self.embedding_service.embed_text(query)

        # Search vector store
        results = self.vector_store.query(
            collection_name,
            query_embedding.tolist(),
            n_results=top_k
        )

        # Format results
        retrieved_chunks = []
        for i, (doc, metadata, distance) in enumerate(zip(
            results['documents'],
            results['metadatas'],
            results['distances']
        )):
            retrieved_chunks.append({
                'text': doc,
                'metadata': metadata,
                'distance': distance,
                'rank': i + 1
            })

        return retrieved_chunks

    def retrieve_all(self, collection_name: str) -> List[Dict[str, Any]]:
        """
        Retrieve ALL chunks from a collection (no similarity search).

        Args:
            collection_name: Collection to retrieve from

        Returns:
            List of all chunks with text and metadata
        """
        results = self.vector_store.get_all_documents(collection_name)

        # Format results
        all_chunks = []
        for i, (doc, metadata) in enumerate(zip(
            results['documents'],
            results['metadatas']
        )):
            all_chunks.append({
                'text': doc,
                'metadata': metadata,
                'rank': i + 1
            })

        return all_chunks

    def generate_response(self, query: str, context_chunks: List[Dict[str, Any]],
                         temperature: float = 0.7, max_tokens: int = 512, stream: bool = False):
        """
        Generate response using Ollama LLM.

        Args:
            query: User question
            context_chunks: Retrieved context chunks
            temperature: LLM temperature
            max_tokens: Max tokens to generate
            stream: If True, returns a generator that yields response chunks

        Returns:
            Dictionary with answer and metadata (if stream=False)
            OR Generator that yields text chunks (if stream=True)
        """
        # Build context from chunks (no chunk numbering)
        context = "\n\n".join([chunk['text'] for chunk in context_chunks])

        # Build prompt
        prompt = f"""You are a helpful tutor. Answer the question based on the provided context.

Context:
{context}

Question: {query}

Answer: Provide a clear and concise answer based on the context above. If the context doesn't contain enough information, say so."""

        # Call Ollama API
        try:
            response = requests.post(
                f"{self.ollama_base_url}/api/generate",
                json={
                    "model": self.llm_model,
                    "prompt": prompt,
                    "stream": stream,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens
                    }
                },
                timeout=120,  # Increased timeout for streaming
                stream=stream
            )

            if response.status_code != 200:
                error_msg = f"Error: Ollama returned status {response.status_code}"
                if stream:
                    yield f"data: {json.dumps({'error': True, 'text': error_msg})}\n\n"
                else:
                    return {'answer': error_msg, 'error': True}
                return

            if stream:
                # Stream the response
                for line in response.iter_lines():
                    if line:
                        try:
                            chunk = json.loads(line)
                            if 'response' in chunk:
                                # Send each token as it arrives
                                yield f"data: {json.dumps({'text': chunk['response'], 'done': chunk.get('done', False)})}\n\n"
                        except json.JSONDecodeError:
                            continue
            else:
                # Non-streaming response
                result = response.json()
                return {
                    'answer': result['response'],
                    'model': self.llm_model,
                    'context_used': len(context_chunks)
                }

        except requests.exceptions.ConnectionError:
            error_msg = "Error: Could not connect to Ollama. Make sure Ollama is running (ollama serve)."
            if stream:
                yield f"data: {json.dumps({'error': True, 'text': error_msg})}\n\n"
            else:
                return {'answer': error_msg, 'error': True}
        except Exception as e:
            error_msg = f"Error generating response: {str(e)}"
            if stream:
                yield f"data: {json.dumps({'error': True, 'text': error_msg})}\n\n"
            else:
                return {'answer': error_msg, 'error': True}

    def query(self, question: str, collection_name: str, top_k: int = 5) -> Dict[str, Any]:
        """
        Complete RAG pipeline: retrieve and generate.

        Args:
            question: User question
            collection_name: Collection to search
            top_k: Number of chunks to retrieve

        Returns:
            Dictionary with answer and sources
        """
        print(f"\n🔍 Query: {question}")

        # Retrieve relevant chunks
        print(f"  📚 Retrieving top {top_k} relevant chunks...")
        chunks = self.retrieve(question, collection_name, top_k)
        print(f"     ✓ Retrieved {len(chunks)} chunks")

        # Generate response
        print(f"  🤖 Generating response with {self.llm_model}...")
        response = self.generate_response(question, chunks)

        return {
            'question': question,
            'answer': response['answer'],
            'sources': chunks,
            'metadata': {
                'model': response.get('model', self.llm_model),
                'chunks_retrieved': len(chunks),
                'error': response.get('error', False)
            }
        }

    def check_ollama_status(self) -> Dict[str, Any]:
        """
        Check if Ollama is running and model is available.

        Returns:
            Status dictionary
        """
        try:
            # Check if Ollama is running
            response = requests.get(f"{self.ollama_base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m['name'] for m in models]

                return {
                    'ollama_running': True,
                    'available_models': model_names,
                    'selected_model': self.llm_model,
                    'model_available': any(self.llm_model in name for name in model_names)
                }
            else:
                return {'ollama_running': False, 'error': f"Status code: {response.status_code}"}

        except requests.exceptions.ConnectionError:
            return {
                'ollama_running': False,
                'error': 'Connection refused. Run: ollama serve'
            }
        except Exception as e:
            return {
                'ollama_running': False,
                'error': str(e)
            }


