"""
SQL retry logic with schema-aware prompting.
"""
import logging
from typing import List, Optional

from services.db.sql_rewriter import rewrite_sql
from services.llm.safe_llm import safe_ask_llm
from services.schema.selection import build_selected_tables_text

logger = logging.getLogger(__name__)


def retry_sql_generation(
    original_query: str,
    error: str,
    db_name: str,
    selected_tables: Optional[List[str]] = None,
    context: str = "",
) -> str:
    """Generate corrected SQL based on the execution error and active schema."""
    logger.warning("Retrying SQL generation due to error: %s", error)

    schema_text = build_selected_tables_text(db_name, selected_tables)
    scope_text = ", ".join(selected_tables or []) or "all available tables"

    prompt = f"""
The following SQLite query failed.

FAILED SQL:
{original_query}

ERROR:
{error}

AVAILABLE TABLE SCOPE:
{scope_text}

SCHEMA DETAILS:
{schema_text}

RETRIEVED CONTEXT:
{context}

Fix the SQL using the exact real table and column names from the schema.
Do not use markdown fences.
Return ONLY the corrected SQLite query.
""".strip()

    try:
        corrected = safe_ask_llm(prompt, fallback=original_query)
        return rewrite_sql(corrected.strip(), db_name=db_name)
    except Exception as exc:
        logger.error("SQL retry failed: %s", exc)
        return rewrite_sql(original_query, db_name=db_name)
