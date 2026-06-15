"""
Helpers for table-aware schema and prompt context selection.
"""
import logging
from typing import Dict, List, Optional

from services.schema.context_service import get_business_context
from services.schema.metadata_loader import get_table_info
from services.schema.schema_service import get_table_names

logger = logging.getLogger(__name__)


def normalize_selected_tables(db_name: str, selected_tables: Optional[List[str]] = None) -> List[str]:
    """Return the subset of requested tables that exist in the database."""
    available_tables = get_table_names(db_name)
    if not selected_tables:
        return available_tables

    available_lookup = {table.lower(): table for table in available_tables}
    normalized = []
    for table in selected_tables:
        if not table:
            continue
        match = available_lookup.get(str(table).lower())
        if match and match not in normalized:
            normalized.append(match)

    return normalized


def get_table_catalog(db_name: str) -> List[Dict]:
    """Return metadata useful for building a table picker UI."""
    catalog = []
    for table_name in get_table_names(db_name):
        table_info = get_table_info(db_name, table_name) or {}
        columns = table_info.get("columns", [])
        catalog.append({
            "name": table_name,
            "description": table_info.get("description", ""),
            "column_count": len(columns),
            "columns": [
                {
                    "name": column.get("name", ""),
                    "type": column.get("type", ""),
                    "description": column.get("description", ""),
                }
                for column in columns
            ],
        })
    return catalog


def build_selected_tables_text(db_name: str, selected_tables: Optional[List[str]] = None) -> str:
    """Generate table-specific schema text for prompts."""
    tables = normalize_selected_tables(db_name, selected_tables)
    if not tables:
        return ""

    sections = []
    for table_name in tables:
        table_info = get_table_info(db_name, table_name) or {}
        sections.append(f"TABLE: {table_name}")
        description = table_info.get("description", "").strip()
        if description:
            sections.append(f"Description: {description}")

        columns = table_info.get("columns", [])
        if columns:
            sections.append("Columns:")
            for column in columns:
                col_name = column.get("name", "unknown")
                col_type = column.get("type", "unknown")
                col_desc = column.get("description", "")
                line = f"- {col_name} ({col_type})"
                if col_desc:
                    line += f": {col_desc}"
                sections.append(line)

        sections.append("")

    return "\n".join(sections).strip()


def build_scope_text(db_name: str, selected_tables: Optional[List[str]] = None) -> str:
    """Explain the current table scope for prompts and UI."""
    tables = normalize_selected_tables(db_name, selected_tables)
    if not tables:
        return "No valid tables were selected."
    return f"Selected tables: {', '.join(tables)}"


def build_business_context_text(db_name: str, selected_tables: Optional[List[str]] = None) -> str:
    """Return business context plus active table scope."""
    business_context = get_business_context(db_name).strip()
    scope_text = build_scope_text(db_name, selected_tables)
    return f"{business_context}\n\n{scope_text}".strip()


def build_retrieval_query(query: str, selected_tables: Optional[List[str]] = None) -> str:
    """Bias retrieval toward the selected tables."""
    if not selected_tables:
        return query
    return f"{query}\nFocus on these tables: {', '.join(selected_tables)}"


def filter_chunks_for_tables(chunks: List[str], selected_tables: Optional[List[str]] = None) -> List[str]:
    """Keep chunks that likely match the selected tables when a scope is provided."""
    if not selected_tables:
        return chunks

    lowered_tables = [table.lower() for table in selected_tables]
    filtered = [
        chunk for chunk in chunks
        if any(table in chunk.lower() for table in lowered_tables)
    ]
    return filtered or chunks
