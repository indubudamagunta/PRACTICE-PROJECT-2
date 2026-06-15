"""
Load schema metadata from database-specific metadata.json files.
"""
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from core.config import METADATA_DIR

logger = logging.getLogger(__name__)

_metadata_cache: Dict[str, Dict] = {}


def _resolve_metadata_file(db_name: str) -> Path:
    """Return the metadata file path for a specific database."""
    direct_file = Path(METADATA_DIR) / "metadata.json"
    db_specific_file = Path(METADATA_DIR) / db_name / "metadata.json"

    if db_specific_file.exists():
        return db_specific_file
    if direct_file.exists():
        return direct_file

    return db_specific_file


def load_metadata(db_name: str) -> Dict:
    """Load metadata for a specific database."""
    if db_name in _metadata_cache:
        return _metadata_cache[db_name]

    metadata_file = _resolve_metadata_file(db_name)
    if not metadata_file.exists():
        logger.warning("Metadata file not found for %s: %s", db_name, metadata_file)
        _metadata_cache[db_name] = {}
        return _metadata_cache[db_name]

    try:
        with open(metadata_file, "r", encoding="utf-8") as file:
            _metadata_cache[db_name] = json.load(file)
        logger.info("Loaded metadata for %s from %s", db_name, metadata_file)
        return _metadata_cache[db_name]
    except Exception as exc:
        logger.error("Failed to load metadata for %s: %s", db_name, exc)
        _metadata_cache[db_name] = {}
        return _metadata_cache[db_name]


def clear_metadata_cache(db_name: Optional[str] = None) -> None:
    """Clear metadata cache for one database or all databases."""
    if db_name is None:
        _metadata_cache.clear()
        return
    _metadata_cache.pop(db_name, None)


def get_schema_text_from_metadata(db_name: str) -> str:
    """Generate schema text from metadata."""
    metadata = load_metadata(db_name)
    if not metadata:
        return "No schema metadata available."

    schema_parts = []
    for table_name, table_info in metadata.items():
        schema_parts.append(f"\n=== TABLE: {table_name} ===")
        schema_parts.append(f"Description: {table_info.get('description', 'No description')[:200]}")
        schema_parts.append("Columns:")

        for col in table_info.get("columns", []):
            col_name = col.get("name", "unknown")
            col_type = col.get("type", "unknown")
            col_desc = col.get("description", "")[:100]
            is_pk = str(col.get("is_primary_key", False)).lower() == "true"

            pk_marker = " (PK)" if is_pk else ""
            schema_parts.append(f"  - {col_name}: {col_type}{pk_marker}")
            if col_desc:
                schema_parts.append(f"      {col_desc}")

        schema_parts.append("")

    return "\n".join(schema_parts)


def get_table_names_from_metadata(db_name: str) -> List[str]:
    """Get list of table names from metadata."""
    return list(load_metadata(db_name).keys())


def get_table_info(db_name: str, table_name: str) -> Optional[Dict]:
    """Get information for a specific table."""
    return load_metadata(db_name).get(table_name)


def get_relationships(db_name: str) -> List[str]:
    """Extract relationship hints from metadata descriptions."""
    metadata = load_metadata(db_name)
    relationships = []

    for table_name, table_info in metadata.items():
        description = table_info.get("description", "")
        if "=" in description or "foreign key" in description.lower():
            relationships.append(f"{table_name}: {description[:150]}")

    return relationships
