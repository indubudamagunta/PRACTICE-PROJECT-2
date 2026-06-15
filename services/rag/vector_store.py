"""
FAISS vector store wrapper
"""
import faiss
import numpy as np
import json
import logging
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)


class VectorStore:
    """FAISS-based vector store"""
    
    def __init__(self, dimension: int):
        self.dimension = dimension
        self.index = faiss.IndexFlatL2(dimension)
        self.texts: List[str] = []
        logger.info(f"Created vector store with dimension {dimension}")
    
    def add(self, embeddings: np.ndarray, texts: List[str]) -> None:
        """Add vectors and texts to store"""
        if len(embeddings) != len(texts):
            raise ValueError("Number of embeddings must match number of texts")
        
        # Ensure float32
        embeddings = embeddings.astype('float32')
        
        # Add to index
        self.index.add(embeddings)
        self.texts.extend(texts)
        
        logger.info(f"Added {len(embeddings)} vectors to store (total: {len(self.texts)})")
    
    def search(self, query_embedding: np.ndarray, k: int = 5) -> List[str]:
        """Search for similar vectors"""
        if len(self.texts) == 0:
            logger.warning("Searching empty vector store")
            return []
        
        # Ensure float32 and correct shape
        query_embedding = query_embedding.astype('float32')
        if query_embedding.ndim == 1:
            query_embedding = query_embedding.reshape(1, -1)
        
        # Search
        distances, indices = self.index.search(query_embedding, min(k, len(self.texts)))
        
        # Get results
        results = [self.texts[i] for i in indices[0] if i < len(self.texts)]
        
        logger.info(f"Found {len(results)} results")
        return results
    
    def __len__(self) -> int:
        return len(self.texts)

    def save(self, filepath: str) -> None:
        """Persist FAISS index and associated texts."""
        path = Path(filepath)
        path.mkdir(parents=True, exist_ok=True)

        index_file = path / "faiss.index"
        texts_file = path / "texts.json"

        faiss.write_index(self.index, str(index_file))
        with open(texts_file, "w", encoding="utf-8") as f:
            json.dump(self.texts, f, ensure_ascii=False, indent=2)

        logger.info(f"Vector store persisted to {path}")

    @classmethod
    def load(cls, filepath: str) -> "VectorStore":
        """Load vector store from persistence."""
        path = Path(filepath)
        index_file = path / "faiss.index"
        texts_file = path / "texts.json"

        if not index_file.exists() or not texts_file.exists():
            raise FileNotFoundError(f"Vector store data missing at {path}")

        index = faiss.read_index(str(index_file))
        with open(texts_file, "r", encoding="utf-8") as f:
            texts = json.load(f)

        dimension = index.d if hasattr(index, "d") else index.ntotal
        store = cls(dimension)
        store.index = index
        store.texts = texts

        logger.info(f"Vector store loaded from {path} with {len(texts)} entries")
        return store
