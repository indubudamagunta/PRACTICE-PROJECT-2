"""
SQL rewriting and normalization for SQLite compatibility and schema-aware cleanup.
"""
import logging
import re
from typing import Dict, Optional

from services.schema.metadata_loader import get_table_info
from services.schema.schema_service import get_table_names

logger = logging.getLogger(__name__)

ALIAS_PATTERN = re.compile(
    r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)\s+(?:AS\s+)?([A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE,
)
COLUMN_REF_PATTERN = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\b")


def _normalize_identifier(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _extract_sql_block(query: str) -> str:
    """Strip markdown fences and isolate the SQL body."""
    if not query or not isinstance(query, str):
        return query

    cleaned = query.strip()
    cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = re.sub(r"^SQL\s+QUERY\s*:\s*", "", cleaned, flags=re.IGNORECASE)

    select_match = re.search(r"\bSELECT\b", cleaned, re.IGNORECASE)
    if select_match:
        cleaned = cleaned[select_match.start():]

    return cleaned.strip()


def _get_alias_table_map(query: str) -> Dict[str, str]:
    alias_map: Dict[str, str] = {}
    for table_name, alias in ALIAS_PATTERN.findall(query):
        alias_map[alias] = table_name
    return alias_map


def _get_canonical_column(table_name: str, column_name: str, db_name: Optional[str]) -> Optional[str]:
    if not db_name:
        return None

    table_info = get_table_info(db_name, table_name) or {}
    columns = table_info.get("columns", [])
    if not columns:
        return None

    normalized_target = _normalize_identifier(column_name)
    canonical_lookup = {
        _normalize_identifier(column.get("name", "")): column.get("name", "")
        for column in columns
        if column.get("name")
    }

    direct = canonical_lookup.get(normalized_target)
    if direct:
        return direct

    table_id_key = f"{_normalize_identifier(table_name)}id"
    if normalized_target == table_id_key:
        for preferred in ("ID", "Id", "id"):
            for column in columns:
                if column.get("name") == preferred:
                    return column["name"]

    return None


def _repair_alias_column_refs(query: str, db_name: Optional[str]) -> str:
    alias_map = _get_alias_table_map(query)
    if not alias_map:
        return query

    def replace(match: re.Match) -> str:
        alias = match.group(1)
        column = match.group(2)
        table_name = alias_map.get(alias)
        if not table_name:
            return match.group(0)

        canonical = _get_canonical_column(table_name, column, db_name)
        if not canonical or canonical == column:
            return match.group(0)
        return f"{alias}.{canonical}"

    return COLUMN_REF_PATTERN.sub(replace, query)


def _enforce_known_tables(query: str, db_name: Optional[str]) -> str:
    if not db_name:
        return query

    available_tables = {table.lower(): table for table in get_table_names(db_name)}

    def replace(match: re.Match) -> str:
        keyword = match.group(1)
        table_name = match.group(2)
        alias = match.group(3) or ""
        canonical = available_tables.get(table_name.lower(), table_name)
        suffix = f" {alias}" if alias else ""
        return f"{keyword} {canonical}{suffix}"

    return re.sub(
        r"\b(FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+((?:AS\s+)?[A-Za-z_][A-Za-z0-9_]*))?",
        replace,
        query,
        flags=re.IGNORECASE,
    )


def rewrite_sql(query: str, db_name: Optional[str] = None) -> str:
    """Rewrite SQL for SQLite compatibility and schema correctness."""
    if not query or not isinstance(query, str):
        return query

    original = query
    query = _extract_sql_block(query)
    modifications = []

    if query != original.strip():
        modifications.append("stripped markdown wrappers")

    # Fix DATE_FORMAT to strftime
    if "DATE_FORMAT" in query.upper():
        query = re.sub(
            r"DATE_FORMAT\((.*?),\s*'%Y-%m'\)",
            r"strftime('%Y-%m', \1)",
            query,
            flags=re.IGNORECASE,
        )
        modifications.append("converted DATE_FORMAT")

    # Fix NOW() to datetime('now')
    if "NOW()" in query.upper():
        query = re.sub(r"NOW\(\)", "datetime('now')", query, flags=re.IGNORECASE)
        modifications.append("converted NOW()")

    # Fix IF() to CASE
    if "IF(" in query.upper():
        query = re.sub(
            r"IF\((.*?),(.*?),(.*?)\)",
            r"CASE WHEN \1 THEN \2 ELSE \3 END",
            query,
            flags=re.IGNORECASE,
        )
        modifications.append("converted IF()")

    # Fix LIMIT syntax
    if "LIMIT" in query.upper():
        updated = re.sub(
            r"LIMIT\s+(\d+)\s*,\s*(\d+)",
            r"LIMIT \2 OFFSET \1",
            query,
            flags=re.IGNORECASE,
        )
        if updated != query:
            query = updated
            modifications.append("fixed LIMIT syntax")

    if db_name:
        updated = _enforce_known_tables(query, db_name)
        if updated != query:
            query = updated
            modifications.append("normalized table names")

        updated = _repair_alias_column_refs(query, db_name)
        if updated != query:
            query = updated
            modifications.append("normalized column references")

    query = query.strip().rstrip(";") + ";"

    if modifications:
        logger.info("SQL modifications: %s", ", ".join(modifications))

    return query
