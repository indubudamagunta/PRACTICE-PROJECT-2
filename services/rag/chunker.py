"""
Text chunking for RAG
"""
import logging
from typing import List

logger = logging.getLogger(__name__)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping chunks
    
    Args:
        text: Text to chunk
        chunk_size: Maximum characters per chunk
        overlap: Overlap between chunks
    
    Returns:
        List of text chunks
    """
    if not text:
        return []
    
    if len(text) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        hard_end = min(start + chunk_size, len(text))
        end = hard_end
        
        # Try to end at a sentence boundary
        if end < len(text):
            # Look for last sentence boundary
            last_period = text.rfind('.', start, end)
            last_newline = text.rfind('\n', start, end)
            last_boundary = max(last_period, last_newline)
            
            if last_boundary > start:
                end = last_boundary + 1

        # Guarantee forward progress even when a nearby boundary would
        # otherwise cause overlap math to reuse the same window forever.
        if end <= start:
            end = hard_end
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # Move start with overlap
        next_start = end - overlap
        if next_start <= start:
            next_start = end
        start = next_start
    
    logger.info(f"Chunked text into {len(chunks)} chunks (size={chunk_size})")
    return chunks
