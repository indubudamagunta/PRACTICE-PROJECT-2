"""
Database engine management
"""
import os
import logging
from pathlib import Path
from sqlalchemy import create_engine, Engine, text
from core.config import DATABASES_DIR

logger = logging.getLogger(__name__)

_engine_cache = {}


def get_engine(db_name: str) -> Engine:
    """Get SQLAlchemy engine for database"""
    if db_name in _engine_cache:
        return _engine_cache[db_name]
    
    db_path = Path(DATABASES_DIR) / db_name / f"{db_name}.db"
    
    if not db_path.exists():
        raise ValueError(f"Database not found: {db_name} at {db_path}")
    
    logger.info(f"Loading engine for DB: {db_name} at {db_path}")
    
    # Create engine with SQLite specific settings
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},  # For SQLite
        echo=False  # Set to True for debugging SQL
    )
    
    # Test connection using text() wrapper
    try:
        with engine.connect() as conn:
            # Use text() for SQLite compatibility
            result = conn.execute(text("SELECT 1"))
            result.fetchone()
        logger.info(f"✅ Database connection successful: {db_name}")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise
    
    _engine_cache[db_name] = engine
    return engine


def list_databases() -> list:
    """List available databases"""
    db_path = Path(DATABASES_DIR)
    if not db_path.exists():
        return []
    
    databases = []
    for item in db_path.iterdir():
        if item.is_dir():
            db_file = item / f"{item.name}.db"
            if db_file.exists():
                databases.append(item.name)
    return databases