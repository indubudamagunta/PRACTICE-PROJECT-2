"""
Environment validation
"""
import os
import logging
from pathlib import Path
from core.config import DATABASES_DIR, GROQ_API_KEY

logger = logging.getLogger(__name__)


def validate_environment() -> bool:
    """Validate all required components"""
    errors = []
    warnings = []
    
    # Check API key
    if not GROQ_API_KEY:
        errors.append("GROQ_API_KEY environment variable is not set")
    elif GROQ_API_KEY == "your-groq-api-key-here":
        warnings.append("Using default API key - please set a real key")
    
    # Check databases directory
    db_path = Path(DATABASES_DIR)
    if not db_path.exists():
        errors.append(f"DATABASES_DIR does not exist: {DATABASES_DIR}")
    else:
        # Check for databases
        databases = []
        for item in db_path.iterdir():
            if item.is_dir():
                db_file = item / f"{item.name}.db"
                if db_file.exists():
                    databases.append(item.name)
                    
                # Check for business context
                context_file = item / "business_context.txt"
                if context_file.exists():
                    logger.info(f"Found business context for {item.name}")
                else:
                    warnings.append(f"No business_context.txt found for {item.name}")
                
                # Check for metadata
                metadata_file = item / "metadata.json"
                if metadata_file.exists():
                    logger.info(f"Found metadata for {item.name}")
        
        if not databases:
            warnings.append("No databases found. Create a database in DATABASES_DIR")
        else:
            logger.info(f"Found databases: {', '.join(databases)}")
    
    # Report validation results
    if errors:
        for error in errors:
            logger.error(f"❌ {error}")
        raise RuntimeError("Environment validation failed")
    
    for warning in warnings:
        logger.warning(f"⚠️ {warning}")
    
    logger.info("✅ Environment validation passed")
    return True