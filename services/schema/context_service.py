"""
Business context management
"""
import logging
from pathlib import Path
from typing import Dict, Any
from core.config import DATABASES_DIR

logger = logging.getLogger(__name__)


def load_business_context_from_file(db_name: str) -> str:
    """Load business context from file in database directory"""
    context_file = Path(DATABASES_DIR) / db_name / "business_context.txt"
    
    if context_file.exists():
        try:
            with open(context_file, 'r', encoding='utf-8') as f:
                content = f.read()
                logger.info(f"Loaded business context for {db_name} ({len(content)} chars)")
                return content
        except Exception as e:
            logger.error(f"Failed to load business context: {e}")
    
    return ""


def get_business_context(db_name: str) -> str:
    """Get business context for database"""
    # Try to load from file first
    context = load_business_context_from_file(db_name)
    
    if context:
        return context
    
    # Default context for CRM database
    return f"""
    This is a CRM and Campaign Management Database for {db_name}.
    
    Key tables include:
    - Account: Organizations or households
    - Contact: Individual people
    - Campaign: Marketing and fundraising initiatives
    - Opportunity: Donations and revenue
    - Actions_Taken: Engagement activities
    - Contact_Interest: Interests expressed by contacts
    - Fulfillment: Delivery of promised items
    
    Use this context to understand the business meaning of the data.
    """


def save_business_context(db_name: str, context: str) -> bool:
    """Save business context for database"""
    context_file = Path(DATABASES_DIR) / db_name / "business_context.txt"
    context_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(context_file, "w", encoding='utf-8') as f:
            f.write(context)
        logger.info(f"Saved business context for {db_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to save business context: {e}")
        return False