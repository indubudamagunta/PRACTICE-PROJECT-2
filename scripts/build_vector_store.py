#!/usr/bin/env python3
"""Build and persist the RAG vector store for a database."""

import argparse
import logging
import os
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and persist RAG vector store for a database")
    parser.add_argument("--db", default="crm_db", help="Database name to build for")
    parser.add_argument("--force", action="store_true", help="Force rebuild even if cached data exists")
    parser.add_argument(
        "--embedding-backend",
        default="hash",
        choices=["hash", "sentence_transformer"],
        help="Embedding backend to use for vector creation",
    )
    parser.add_argument("--model", default=None, help="Embedding model override")
    parser.add_argument("--batch-size", type=int, default=2, help="Embedding batch size override")
    parser.add_argument("--threads", type=int, default=1, help="CPU threads to use for embeddings")
    parser.add_argument("--timeout", type=int, default=None, help="Build timeout in seconds")
    return parser.parse_args()


def apply_overrides(args: argparse.Namespace) -> None:
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ["EMBEDDING_BACKEND"] = args.embedding_backend
    os.environ["EMBEDDING_THREADS"] = str(max(1, args.threads))
    os.environ["OMP_NUM_THREADS"] = str(max(1, args.threads))
    os.environ["OPENBLAS_NUM_THREADS"] = str(max(1, args.threads))
    os.environ["MKL_NUM_THREADS"] = str(max(1, args.threads))
    os.environ["NUMEXPR_NUM_THREADS"] = str(max(1, args.threads))
    os.environ.setdefault("RAG_ENABLE_RERANKING", "false")
    logger.info("Using embedding backend: %s", args.embedding_backend)
    logger.info("Using %s CPU thread(s) for embedding", args.threads)
    if args.model:
        os.environ["EMBEDDING_MODEL"] = args.model
        logger.info("Using embedding model override: %s", args.model)
    os.environ["EMBEDDING_BATCH_SIZE"] = str(max(1, args.batch_size))
    logger.info("Using embedding batch size override: %s", args.batch_size)
    if args.timeout is not None:
        os.environ["RAG_BUILD_TIMEOUT"] = str(args.timeout)
        logger.info("Using build timeout override: %ss", args.timeout)


def main() -> None:
    args = parse_args()
    apply_overrides(args)

    from core.config import RAG_CACHE_DIR
    from services.rag.build_service import build_retriever_for_db

    cache_dir = Path(RAG_CACHE_DIR) / args.db
    retriever = build_retriever_for_db(args.db, force=args.force)
    if retriever is None:
        raise SystemExit(f"Failed to build retriever for database '{args.db}'")

    logger.info("Retriever ready for %s with %d chunks", args.db, len(retriever.texts))
    logger.info("Vector store saved under %s", cache_dir)


if __name__ == "__main__":
    main()
