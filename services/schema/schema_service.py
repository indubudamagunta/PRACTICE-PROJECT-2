"""
Database schema extraction with metadata.json support
"""
import sqlite3
import logging
from pathlib import Path
from typing import Dict, List, Optional
from core.config import DATABASES_DIR
from services.schema.metadata_loader import get_schema_text_from_metadata, get_table_info, get_table_names_from_metadata

logger = logging.getLogger(__name__)


def get_schema_text(db_name: str, use_metadata: bool = True) -> str:
    """
    Extract database schema as text
    
    Priority:
    1. Use metadata.json if available
    2. Fall back to database introspection
    """
    if use_metadata:
        metadata_schema = get_schema_text_from_metadata(db_name)
        if metadata_schema and metadata_schema != "No schema metadata available.":
            logger.info("Using schema from metadata.json")
            return metadata_schema
    
    # Fallback to database introspection
    logger.info(f"Falling back to database introspection for {db_name}")
    return _get_schema_from_db(db_name)


def _get_schema_from_db(db_name: str) -> str:
    """Extract schema directly from database"""
    db_path = Path(DATABASES_DIR) / db_name / f"{db_name}.db"
    
    if not db_path.exists():
        logger.error(f"Database not found: {db_name}")
        return ""
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = cursor.fetchall()
        
        schema_parts = []
        
        for (table_name,) in tables:
            # Get table schema
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            
            schema_parts.append(f"Table: {table_name}")
            for col in columns:
                col_name = col[1]
                col_type = col[2]
                nullable = "NULL" if col[3] == 0 else "NOT NULL"
                schema_parts.append(f"  {col_name} {col_type} {nullable}")
            
            schema_parts.append("")
        
        conn.close()
        return "\n".join(schema_parts)
    
    except Exception as e:
        logger.error(f"Failed to extract schema: {e}")
        return ""


def get_table_names(db_name: str) -> List[str]:
    """Get list of table names"""
    # Try metadata first
    metadata_tables = get_table_names_from_metadata(db_name)
    if metadata_tables:
        return metadata_tables
    
    # Fallback to database
    db_path = Path(DATABASES_DIR) / db_name / f"{db_name}.db"
    if not db_path.exists():
        return []
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tables
    except Exception as e:
        logger.error(f"Failed to get table names: {e}")
        return []


def get_column_info(db_name: str, table_name: str) -> List[Dict]:
    """Get column information for a table"""
    # Try metadata first
    table_info = get_table_info(db_name, table_name)
    if table_info:
        return table_info.get('columns', [])
    
    # Fallback to database
    db_path = Path(DATABASES_DIR) / db_name / f"{db_name}.db"
    if not db_path.exists():
        return []
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        conn.close()
        
        return [
            {
                "name": col[1],
                "type": col[2],
                "nullable": col[3] == 0,
                "primary_key": col[5] == 1,
            }
            for col in columns
        ]
    except Exception as e:
        logger.error(f"Failed to get column info: {e}")
        return []
