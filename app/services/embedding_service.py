"""
Embedding service for generating vector embeddings from text.
Uses Sentence Transformers - free and local.
"""
from typing import List, Union
import numpy as np
from sentence_transformers import SentenceTransformer

# Global model cache to avoid reloading
_MODEL_CACHE = {}


class EmbeddingService:
    """Generate embeddings using Sentence Transformers"""

    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        """
        Initialize embedding service.

        Args:
            model_name: Name of the sentence-transformer model
                       Default: 'all-MiniLM-L6-v2' (384 dimensions, fast, good quality)
                       Alternatives: 'all-mpnet-base-v2' (768d, higher quality, slower)
        """
        self.model_name = model_name
        self.model = None
        self._load_model()

    def _load_model(self):
        """Load the sentence transformer model (with caching)"""
        global _MODEL_CACHE

        # Check if model is already loaded
        if self.model_name in _MODEL_CACHE:
            print(f"✓ Using cached embedding model: {self.model_name}")
            self.model = _MODEL_CACHE[self.model_name]
            return

        try:
            import torch
            device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'

            print(f"Loading embedding model: {self.model_name}...")
            self.model = SentenceTransformer(self.model_name, device=device)
            _MODEL_CACHE[self.model_name] = self.model
            print(f"✓ Model loaded successfully and cached")
            print(f"  - Device: {device}")
            print(f"  - Embedding dimension: {self.get_embedding_dimension()}")
        except Exception as e:
            raise Exception(f"Failed to load model {self.model_name}: {str(e)}")

    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this model"""
        return self.model.get_sentence_embedding_dimension()

    def embed_text(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Numpy array of embeddings
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding

    def embed_batch(self, texts: List[str], batch_size: int = 128, show_progress: bool = True) -> List[np.ndarray]:
        """
        Generate embeddings for multiple texts efficiently.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts to process at once
            show_progress: Show progress bar

        Returns:
            List of numpy arrays (embeddings)
        """
        if not texts:
            return []

        # Filter out empty texts
        valid_texts = [t for t in texts if t and t.strip()]
        if not valid_texts:
            raise ValueError("No valid texts to embed")

        embeddings = self.model.encode(
            valid_texts,
            batch_size=batch_size,
            show_progress_bar=show_progress,
            convert_to_numpy=True
        )

        return embeddings.tolist()

    def embed_chunks(self, chunks: List[dict], batch_size: int = 128) -> List[dict]:
        """
        Embed a list of text chunks (from document processor).

        Args:
            chunks: List of chunk dictionaries with 'text' key
            batch_size: Batch size for processing

        Returns:
            List of chunks with added 'embedding' field
        """
        if not chunks:
            return []

        # Extract texts
        texts = [chunk['text'] for chunk in chunks]

        # Generate embeddings
        embeddings = self.embed_batch(texts, batch_size=batch_size)

        # Add embeddings to chunks
        for chunk, embedding in zip(chunks, embeddings):
            chunk['embedding'] = embedding

        return chunks

    def compute_similarity(self, embedding1: Union[np.ndarray, List],
                          embedding2: Union[np.ndarray, List]) -> float:
        """
        Compute cosine similarity between two embeddings.

        Args:
            embedding1: First embedding
            embedding2: Second embedding

        Returns:
            Similarity score (0-1, higher is more similar)
        """
        # Convert to numpy if needed
        if isinstance(embedding1, list):
            embedding1 = np.array(embedding1)
        if isinstance(embedding2, list):
            embedding2 = np.array(embedding2)

        # Compute cosine similarity
        dot_product = np.dot(embedding1, embedding2)
        norm1 = np.linalg.norm(embedding1)
        norm2 = np.linalg.norm(embedding2)

        similarity = dot_product / (norm1 * norm2)
        return float(similarity)

    def find_most_similar(self, query_embedding: Union[np.ndarray, List],
                         candidate_embeddings: List[Union[np.ndarray, List]],
                         top_k: int = 5) -> List[tuple]:
        """
        Find most similar embeddings to a query.

        Args:
            query_embedding: Query embedding
            candidate_embeddings: List of candidate embeddings
            top_k: Number of top results to return

        Returns:
            List of (index, similarity_score) tuples, sorted by similarity
        """
        if not candidate_embeddings:
            return []

        # Compute similarities
        similarities = []
        for idx, candidate in enumerate(candidate_embeddings):
            sim = self.compute_similarity(query_embedding, candidate)
            similarities.append((idx, sim))

        # Sort by similarity (descending) and return top k
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:top_k]


