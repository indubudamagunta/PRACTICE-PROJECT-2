"""
LLM client for Groq API with mock fallback
"""
import logging
from openai import OpenAI
from core.config import GROQ_API_KEY, GROQ_BASE_URL, DEFAULT_LLM_MODEL

logger = logging.getLogger(__name__)

_client = None
_model = DEFAULT_LLM_MODEL
_use_mock = False


def get_llm_client() -> OpenAI:
    """Get or create LLM client"""
    global _client, _use_mock
    
    # Check if we should use mock
    if not GROQ_API_KEY or GROQ_API_KEY in ["your-groq-api-key-here", "your-actual-groq-api-key-here"]:
        _use_mock = True
        logger.warning("No valid API key found. Using MOCK mode for testing.")
        return None
    
    if _client is None:
        logger.info(f"Initializing LLM client with model: {_model}")
        _client = OpenAI(
            api_key=GROQ_API_KEY,
            base_url=GROQ_BASE_URL,
            timeout=20.0,
        )
    return _client


def ask_llm(prompt: str, max_tokens: int = 1000) -> str:
    """Send prompt to LLM and get response"""
    global _use_mock
    
    # Use mock if no API key
    if _use_mock:
        try:
            from services.llm.mock_client import ask_llm_mock
            return ask_llm_mock(prompt, max_tokens)
        except Exception as e:
            logger.warning(f"Mock LLM fallback failed: {e}")
            return "SELECT COUNT(*) FROM Opportunity LIMIT 10"
    
    try:
        client = get_llm_client()
        logger.info(f"Sending prompt to LLM ({len(prompt)} chars)")
        
        model_to_use = _model
        logger.info(f"Using model: {model_to_use}")
        
        response = client.chat.completions.create(
            model=model_to_use,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=0.1,  # Low temperature for consistent SQL generation
        )
        
        content = response.choices[0].message.content
        logger.info(f"LLM response received ({len(content)} chars)")
        return content
        
    except Exception as e:
        logger.error(f"LLM request failed: {e}")
        raise
