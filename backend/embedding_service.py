"""
Embedding Service module for generating text embeddings.
Uses OpenAI's text-embedding-3-large model.
"""

from typing import List
import openai

from .config import config


class EmbeddingService:
    """Service for generating text embeddings using OpenAI."""

    def __init__(self):
        """Initialize the embedding service."""
        self.client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
        self.model = config.EMBEDDING_MODEL
        self.dimensions = config.EMBEDDING_DIMENSIONS

    def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding for a single text.

        Args:
            text: The text to embed

        Returns:
            List of floats representing the embedding vector
        """
        try:
            # Clean and truncate text if needed
            text = self._preprocess_text(text)
            print(f"[Embedding] Getting single embedding ({len(text)} chars)...")

            response = self.client.embeddings.create(
                input=text,
                model=self.model
            )

            print(f"[Embedding] Received embedding (dim: {len(response.data[0].embedding)})")
            return response.data[0].embedding

        except Exception as e:
            print(f"[Embedding] ERROR generating embedding: {e}")
            raise

    def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Get embeddings for multiple texts in a single API call.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        try:
            print(f"[Embedding] Getting batch embeddings for {len(texts)} texts...")
            # Clean and truncate texts
            texts = [self._preprocess_text(t) for t in texts]

            # OpenAI allows up to 2048 texts per batch
            batch_size = 2048
            all_embeddings = []

            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                print(f"[Embedding] Processing batch {i//batch_size + 1} ({len(batch)} texts)...")

                response = self.client.embeddings.create(
                    input=batch,
                    model=self.model
                )

                # Sort by index to maintain order
                sorted_data = sorted(response.data, key=lambda x: x.index)
                batch_embeddings = [item.embedding for item in sorted_data]
                all_embeddings.extend(batch_embeddings)

            print(f"[Embedding] Received {len(all_embeddings)} embeddings")
            return all_embeddings

        except Exception as e:
            print(f"[Embedding] ERROR generating batch embeddings: {e}")
            raise

    def _preprocess_text(self, text: str) -> str:
        """
        Preprocess text before embedding.

        Args:
            text: Raw text

        Returns:
            Cleaned and truncated text
        """
        # Remove excessive whitespace
        text = ' '.join(text.split())

        # Truncate if too long (model has token limit)
        # Approximate: 1 token ≈ 4 characters
        max_chars = 8000 * 4  # ~8000 tokens
        if len(text) > max_chars:
            text = text[:max_chars]

        return text

    def calculate_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score (0 to 1)
        """
        import math

        dot_product = sum(a * b for a, b in zip(embedding1, embedding2))
        magnitude1 = math.sqrt(sum(a * a for a in embedding1))
        magnitude2 = math.sqrt(sum(b * b for b in embedding2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)


# Create singleton embedding service instance
embedding_service = EmbeddingService()
