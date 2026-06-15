"""
Lightweight helpers for building retrievers without importing chat UI code.
"""
import logging
from pathlib import Path
from typing import Optional

from core.config import RAG_CACHE_DIR, RAG_CHUNK_SIZE
from services.rag.chunker import chunk_text
from services.rag.retriever import Retriever
from services.schema.context_service import get_business_context
from services.schema.metadata_loader import get_relationships
from services.schema.schema_service import get_schema_text

logger = logging.getLogger(__name__)


def collect_rag_documents(db_name: str) -> list[str]:
    """Collect and chunk schema/business documents for one database."""
    schema = get_schema_text(db_name) or ""
    business_context = get_business_context(db_name) or ""
    relationships = get_relationships(db_name) or []

    documents = [
        f"DATABASE SCHEMA:\n{schema}",
        f"BUSINESS CONTEXT:\n{business_context}",
    ]
    if relationships:
        documents.append(f"RELATIONSHIPS:\n{chr(10).join(relationships[:20])}")

    chunked_docs = []
    for document in documents:
        if not document:
            continue
        if len(document) > RAG_CHUNK_SIZE:
            chunked_docs.extend(chunk_text(document, RAG_CHUNK_SIZE))
        else:
            chunked_docs.append(document)

    logger.info("Collected %d chunks for %s", len(chunked_docs), db_name)
    return chunked_docs


def build_retriever_for_db(db_name: str, force: bool = False) -> Optional[Retriever]:
    """Build or load the retriever cache for a database."""
    cache_dir = Path(RAG_CACHE_DIR) / db_name
    if force and cache_dir.exists():
        import shutil

        shutil.rmtree(cache_dir)
        logger.info("Removed existing cache at %s", cache_dir)

    retriever = Retriever.load_from_disk(db_name)
    if retriever:
        return retriever

    documents = collect_rag_documents(db_name)
    if not documents:
        logger.warning("No documents collected for %s", db_name)
        return None

    retriever = Retriever()
    retriever.build(documents, db_name=db_name)
    return retriever
