#!/usr/bin/env python3
"""Preload embedding model and retriever cache for a database."""

import argparse
import logging
import sys
import time
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Warm the RAG stack for a database")
    parser.add_argument("--db", default="crm_db", help="Database name to preload")
    parser.add_argument("--skip-query-test", action="store_true", help="Skip the sample chat query")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    start_time = time.time()

    print("PRELOADING RAG COMPONENTS")
    print("=" * 60)

    from services.rag.embeddings import get_embedding_model
    from features.chat.service import get_or_create_retriever, handle_chat

    print(f"Database: {args.db}")
    print("\n1. Loading embedding model...")
    model_start = time.time()
    get_embedding_model()
    print(f"   Loaded in {time.time() - model_start:.2f}s")

    print("\n2. Building/loading retriever...")
    retriever_start = time.time()
    retriever = get_or_create_retriever(args.db)
    if retriever is None:
        raise SystemExit(f"Failed to preload retriever for '{args.db}'")
    print(f"   Ready in {time.time() - retriever_start:.2f}s with {len(retriever.texts)} chunks")

    if not args.skip_query_test:
        print("\n3. Running sample query...")
        query_start = time.time()
        result = handle_chat(
            "Show me the most important donation summary",
            args.db,
            timeout=20,
            selected_tables=["Opportunity", "Campaign", "Contact"],
            include_visuals=False,
        )
        print(f"   Completed in {time.time() - query_start:.2f}s")
        if result.get("error"):
            print(f"   Returned error: {result['error']}")
        else:
            print(f"   SQL: {result.get('sql', 'n/a')}")
            print(f"   Rows: {len(result.get('data', []))}")

    print("\n" + "=" * 60)
    print(f"Done in {time.time() - start_time:.2f}s")


if __name__ == "__main__":
    main()
