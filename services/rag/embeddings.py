"""
Embedding model management with a lightweight default backend for CPU-only machines.
"""
import hashlib
import logging
import os
import re
from typing import List, Union

import numpy as np

from core.config import (
    EMBEDDING_BACKEND,
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    EMBEDDING_THREADS,
)

logger = logging.getLogger(__name__)

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", str(EMBEDDING_THREADS))
os.environ.setdefault("OPENBLAS_NUM_THREADS", str(EMBEDDING_THREADS))
os.environ.setdefault("MKL_NUM_THREADS", str(EMBEDDING_THREADS))
os.environ.setdefault("NUMEXPR_NUM_THREADS", str(EMBEDDING_THREADS))

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+")
_model = None


class HashEmbeddingModel:
    """Very lightweight deterministic embedding model based on hashed token counts."""

    def __init__(self, dimension: int):
        self.dimension = max(64, dimension)

    def get_sentence_embedding_dimension(self) -> int:
        return self.dimension

    def encode(self, texts, batch_size=8, show_progress_bar=False, convert_to_numpy=True, normalize_embeddings=False):
        vectors = []
        for text in texts:
            vector = np.zeros(self.dimension, dtype="float32")
            for token in TOKEN_PATTERN.findall((text or "").lower()):
                digest = hashlib.md5(token.encode("utf-8")).hexdigest()
                index = int(digest[:8], 16) % self.dimension
                vector[index] += 1.0

            norm = np.linalg.norm(vector)
            if norm > 0:
                vector = vector / norm
            vectors.append(vector)

        if not vectors:
            return np.zeros((0, self.dimension), dtype="float32")
        return np.vstack(vectors).astype("float32")


def _configure_torch_threads() -> None:
    try:
        import torch

        torch.set_num_threads(max(1, EMBEDDING_THREADS))
        if hasattr(torch, "set_num_interop_threads"):
            torch.set_num_interop_threads(1)
    except Exception as exc:
        logger.debug("Torch thread configuration skipped: %s", exc)


def _load_sentence_transformer():
    from sentence_transformers import SentenceTransformer

    _configure_torch_threads()
    return SentenceTransformer(EMBEDDING_MODEL, device="cpu")


def get_embedding_model():
    """Get or load the configured embedding model."""
    global _model
    if _model is not None:
        return _model

    backend = (EMBEDDING_BACKEND or "hash").lower()
    logger.info("Initializing embedding backend: %s", backend)

    if backend == "sentence_transformer":
        try:
            _model = _load_sentence_transformer()
            logger.info("SentenceTransformer model loaded on CPU: %s", EMBEDDING_MODEL)
        except Exception as exc:
            logger.warning("Falling back to hash embeddings because sentence-transformer failed: %s", exc)
            _model = HashEmbeddingModel(EMBEDDING_DIM)
    else:
        _model = HashEmbeddingModel(EMBEDDING_DIM)
        logger.info("Using lightweight hash embedding model with dimension %d", EMBEDDING_DIM)

    return _model


def embed_text(texts: Union[str, List[str]]) -> np.ndarray:
    """Generate embeddings for text(s)."""
    model = get_embedding_model()

    if isinstance(texts, str):
        texts = [texts]

    if not texts:
        return np.zeros((0, model.get_sentence_embedding_dimension()), dtype="float32")

    logger.info(
        "Generating embeddings for %d texts using backend=%s batch_size=%d",
        len(texts),
        EMBEDDING_BACKEND,
        EMBEDDING_BATCH_SIZE,
    )
    embeddings = model.encode(
        texts,
        batch_size=max(1, EMBEDDING_BATCH_SIZE),
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=False,
    )
    return np.asarray(embeddings, dtype="float32")


def embed_query(query: str) -> np.ndarray:
    """Generate embedding for a query."""
    return embed_text(query)[0]
