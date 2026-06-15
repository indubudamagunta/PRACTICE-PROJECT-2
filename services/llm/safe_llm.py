"""
Safe LLM calls with fallbacks
"""
import logging
from typing import Optional
from services.llm.client import ask_llm

logger = logging.getLogger(__name__)


def safe_ask_llm(prompt: str, fallback: Optional[str] = None, max_retries: int = 1) -> str:
    """
    Call LLM with retry and fallback
    
    Args:
        prompt: The prompt to send
        fallback: Fallback response if all retries fail
        max_retries: Maximum number of retries
    
    Returns:
        LLM response or fallback
    """
    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                logger.info(f"Retry attempt {attempt} for LLM call")
            return ask_llm(prompt)
        except Exception as e:
            logger.error(f"LLM call failed (attempt {attempt + 1}): {e}")
            if attempt == max_retries:
                if fallback:
                    logger.warning("Using fallback response")
                    return fallback
                raise
    
    # Should never reach here
    if fallback:
        return fallback
    raise RuntimeError("All LLM attempts failed")