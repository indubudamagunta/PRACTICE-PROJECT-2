"""
Enhanced retriever with reranking and optimization
"""
import json
import logging
import numpy as np
import time
from pathlib import Path
from typing import List, Optional
from core.config import DATABASES_DIR, RAG_CACHE_DIR, RAG_CHUNK_SIZE, RAG_BUILD_TIMEOUT, RAG_ENABLE_RERANKING
from services.rag.embeddings import embed_text
from services.rag.vector_store import VectorStore

logger = logging.getLogger(__name__)


class Retriever:
    """Enhanced retriever with optimization"""
    
    def __init__(self):
        self.store: Optional[VectorStore] = None
        self.embeddings: Optional[np.ndarray] = None
        self.texts: List[str] = []
        self._build_time = None
        self._is_building = False

    @staticmethod
    def _cache_path(db_name: str) -> Path:
        return Path(RAG_CACHE_DIR) / db_name

    @classmethod
    def load_from_disk(cls, db_name: str) -> Optional["Retriever"]:
        path = cls._cache_path(db_name)
        if not path.exists():
            logger.info(f"No cached retriever found for {db_name} at {path}")
            return None

        try:
            retriever = cls()
            retriever.store = VectorStore.load(str(path))
            retriever.texts = list(retriever.store.texts)

            embeddings_file = path / "embeddings.npy"
            if RAG_ENABLE_RERANKING and embeddings_file.exists():
                retriever.embeddings = np.load(str(embeddings_file))

            logger.info(f"Loaded retriever from disk for {db_name} with {len(retriever.texts)} chunks")

            if cls._is_rebuild_required(db_name, path):
                logger.info(f"Retriever cache stale for {db_name}; rebuild required")
                return None

            return retriever
        except Exception as e:
            logger.error(f"Failed to load retriever from disk: {e}")
            return None

    @classmethod
    def _is_rebuild_required(cls, db_name: str, path: Path) -> bool:
        """Check if retriever cache is stale compared to source DB and metadata"""
        try:
            cache_meta_file = path / "meta.json"
            if not cache_meta_file.exists():
                return True

            with open(cache_meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)

            # source file timestamps
            sources = []
            db_file = Path(DATABASES_DIR) / db_name / f"{db_name}.db"
            if db_file.exists():
                sources.append(db_file)

            schema_file = Path(DATABASES_DIR) / db_name / "metadata.json"
            if schema_file.exists():
                sources.append(schema_file)

            for source in sources:
                if source.stat().st_mtime > meta.get("built_at", 0):
                    return True

            return False
        except Exception as e:
            logger.error(f"Failed to determine stale retriever status: {e}")
            return True

    def save_to_disk(self, db_name: str) -> None:
        path = self._cache_path(db_name)
        path.mkdir(parents=True, exist_ok=True)

        if self.store:
            self.store.save(str(path))

        if RAG_ENABLE_RERANKING and self.embeddings is not None:
            np.save(str(path / "embeddings.npy"), self.embeddings)

        meta = {
            "db_name": db_name,
            "num_texts": len(self.texts),
            "built_at": time.time(),
        }

        with open(path / "meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

        logger.info(f"Saved retriever to disk at {path}")
    
    def build(self, documents: List[str], db_name: Optional[str] = None) -> None:
        """Build index from documents with progress logging"""
        if self._is_building:
            logger.warning("Retriever already building")
            return
        
        if not documents:
            logger.warning("No documents provided for building retriever")
            return
        
        self._is_building = True
        logger.info(f"Building retriever with {len(documents)} documents")
        start_time = time.time()
        
        try:
            # Chunk large documents before embedding
            from services.rag.chunker import chunk_text
            chunked_docs = []
            for doc in documents:
                if len(doc) > 1000:
                    chunked_docs.extend(chunk_text(doc, chunk_size=RAG_CHUNK_SIZE, overlap=50))
                else:
                    chunked_docs.append(doc)
            
            logger.info(f"Chunked into {len(chunked_docs)} documents")
            if not chunked_docs:
                logger.warning("No chunked documents found; nothing to build")
                return
            
            logger.info("Embedding %d chunks", len(chunked_docs))
            embeddings = embed_text(chunked_docs)
            elapsed = time.time() - start_time
            if elapsed > RAG_BUILD_TIMEOUT:
                raise TimeoutError(
                    f"Retriever build exceeded timeout of {RAG_BUILD_TIMEOUT}s"
                )

            self.embeddings = embeddings if RAG_ENABLE_RERANKING else None

            dim = embeddings.shape[1] if embeddings.size else 0
            
            # Build FAISS index
            self.store = VectorStore(dim)
            self.store.add(embeddings, chunked_docs)
            self.texts = chunked_docs
            self._build_time = time.time() - start_time
            
            if db_name:
                self.save_to_disk(db_name)

            logger.info(f"✅ Retriever built in {self._build_time:.2f}s with dimension {dim}")
            
        except Exception as e:
            logger.error(f"Failed to build retriever: {e}")
            raise
        finally:
            self._is_building = False
    
    def retrieve(self, query: str, k: int = 5, rerank: bool = True) -> List[str]:
        """Retrieve relevant documents with timeout protection"""
        if not self.store:
            logger.error("Retriever not built")
            return []
        
        logger.info(f"Retrieving documents for: {query[:50]}...")
        start_time = time.time()
        
        try:
            # Generate query embedding
            query_emb = embed_text(query)
            
            if rerank and RAG_ENABLE_RERANKING and self.embeddings is not None:
                results = self._rerank_results(query_emb, k)
            else:
                results = self.store.search(query_emb, k)
            
            elapsed = time.time() - start_time
            logger.info(f"Retrieved {len(results)} results in {elapsed:.2f}s")
            return results
            
        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            return []
    
    def _rerank_results(self, query_emb: np.ndarray, k: int) -> List[str]:
        """Rerank results using cosine similarity (optimized)"""
        # Flatten query vector so similarity computation works with 1D arrays
        query_vector = np.asarray(query_emb).reshape(-1)

        # Normalize embeddings
        query_norm = query_vector / (np.linalg.norm(query_vector) + 1e-8)

        # Batch compute similarities
        embeddings_norm = self.embeddings / (np.linalg.norm(self.embeddings, axis=1, keepdims=True) + 1e-8)
        scores = embeddings_norm.dot(query_norm)

        # Get top k indices
        top_indices = np.argsort(scores)[-k:][::-1]

        return [self.texts[i] for i in top_indices]
