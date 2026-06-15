"""
Dashboard service with table-aware KPI and insight generation.
"""
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from services.db.executor import execute_query
from services.llm.json_parser import extract_insights_from_response, extract_kpis_from_response
from services.llm.safe_llm import safe_ask_llm
from services.schema.selection import (
    build_business_context_text,
    build_retrieval_query,
    build_scope_text,
    build_selected_tables_text,
    filter_chunks_for_tables,
    normalize_selected_tables,
)
from services.viz.chart_service import create_chart, create_kpi_card
from services.viz.viz_selector import select_chart_type
from features.chat.service import get_or_create_retriever

logger = logging.getLogger(__name__)

SQL_TABLE_PATTERN = re.compile(r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)


def convert_to_serializable(obj: Any) -> Any:
    """Convert numpy/pandas types to JSON-safe Python types."""
    if isinstance(obj, (np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    if isinstance(obj, (np.float64, np.float32, np.float16)):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")
    if isinstance(obj, dict):
        return {key: convert_to_serializable(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [convert_to_serializable(value) for value in obj]
    return obj


def _extract_table_references(sql: str) -> List[str]:
    return list(dict.fromkeys(match.group(1) for match in SQL_TABLE_PATTERN.finditer(sql or "")))


def _is_sql_allowed(sql: str, allowed_tables: Sequence[str]) -> bool:
    referenced_tables = _extract_table_references(sql)
    if not referenced_tables:
        return True

    allowed_lookup = {table.lower() for table in allowed_tables}
    return all(table.lower() in allowed_lookup for table in referenced_tables)


def _build_rag_context(query: str, db_name: str, selected_tables: Optional[List[str]] = None) -> Tuple[str, List[str]]:
    """Retrieve relevant chunks for the active scope."""
    retriever = get_or_create_retriever(db_name)
    if not retriever:
        logger.warning("RAG retriever not available; using schema and business context only")
        return "", []

    retrieval_query = build_retrieval_query(query, selected_tables)
    docs = retriever.retrieve(retrieval_query, k=6)
    filtered_docs = filter_chunks_for_tables(docs, selected_tables)
    return "\n\n".join(filtered_docs), filtered_docs[:3]


def _describe_scope(db_name: str, selected_tables: Optional[List[str]]) -> Tuple[List[str], str, str]:
    allowed_tables = normalize_selected_tables(db_name, selected_tables)
    selected_schema = build_selected_tables_text(db_name, allowed_tables)
    business_context = build_business_context_text(db_name, allowed_tables)
    return allowed_tables, selected_schema, business_context


def _format_sql_result(df: pd.DataFrame) -> Any:
    if df.empty:
        return None
    if len(df.columns) == 1 and len(df.index) == 1:
        return convert_to_serializable(df.iloc[0, 0])
    return convert_to_serializable(df.head(20).to_dict(orient="records"))


def _build_kpi_prompt(
    query: str,
    db_name: str,
    selected_tables: Optional[List[str]],
    rag_context: str,
    max_kpis: int,
) -> str:
    allowed_tables, selected_schema, business_context = _describe_scope(db_name, selected_tables)
    scope_text = build_scope_text(db_name, allowed_tables)
    return f"""
You are an expert analytics engineer for a SQLite CRM database.

BUSINESS CONTEXT:
{business_context}

ACTIVE TABLE SCOPE:
{scope_text}

TABLE DETAILS:
{selected_schema}

RETRIEVED RAG CONTEXT:
{rag_context}

USER REQUEST:
{query}

Create the top {max_kpis} business KPIs for this scope.

Rules:
- Use only these tables: {", ".join(allowed_tables)}
- SQL must be valid SQLite
- Prefer KPI queries that return exactly one value
- Use joins only when required
- Do not invent tables or columns
- Make the KPIs meaningful for executives

Return only valid JSON:
[
  {{
    "title": "Short KPI title",
    "description": "One short executive-friendly sentence",
    "sql": "SELECT ..."
  }}
]
""".strip()


def _build_insight_prompt(
    query: str,
    db_name: str,
    selected_tables: Optional[List[str]],
    rag_context: str,
    max_insights: int,
) -> str:
    allowed_tables, selected_schema, business_context = _describe_scope(db_name, selected_tables)
    scope_text = build_scope_text(db_name, allowed_tables)
    return f"""
You are an analytics copilot for a SQLite CRM database.

BUSINESS CONTEXT:
{business_context}

ACTIVE TABLE SCOPE:
{scope_text}

TABLE DETAILS:
{selected_schema}

RETRIEVED RAG CONTEXT:
{rag_context}

USER REQUEST:
{query}

Create {max_insights} insight specs for the dashboard.

Rules:
- Use only these tables: {", ".join(allowed_tables)}
- SQL must be valid SQLite
- Each SQL query should return data that can be visualized
- Prefer grouped or trend-style analytical outputs
- Do not invent tables or columns
- Titles must be short, clear, and business-facing
- Keep each insight sentence under 22 words
- Avoid technical wording like JSON, dataset, retrieval, chunk, or token
- Do not return markdown code fences
- Prefer titles such as "Top Donor Segments", "Monthly Donation Trend", or "Campaign ROI Snapshot"

Return only valid JSON:
[
  {{
    "title": "Short insight title",
    "insight": "One concise executive summary sentence",
    "sql": "SELECT ..."
  }}
]
""".strip()


def _fallback_kpi_specs(selected_tables: Sequence[str]) -> List[Dict[str, str]]:
    specs = []
    tables = set(selected_tables)

    if "Opportunity" in tables:
        specs.extend([
            {
                "title": "Total Donations",
                "description": "Total donation amount recorded in opportunities",
                "sql": "SELECT IFNULL(SUM(AMOUNT), 0) AS total_donations FROM Opportunity",
            },
            {
                "title": "Donation Count",
                "description": "Total number of recorded donations",
                "sql": "SELECT COUNT(*) AS donation_count FROM Opportunity",
            },
            {
                "title": "Average Donation",
                "description": "Average donation amount",
                "sql": "SELECT IFNULL(AVG(AMOUNT), 0) AS average_donation FROM Opportunity",
            },
            {
                "title": "Unique Donors",
                "description": "Number of distinct donors who made a donation",
                "sql": "SELECT COUNT(DISTINCT CONTACTID) AS unique_donors FROM Opportunity",
            },
        ])

    if "Campaign" in tables:
        specs.append({
            "title": "Active Campaigns",
            "description": "Campaigns currently marked active",
            "sql": "SELECT COUNT(*) AS active_campaigns FROM Campaign WHERE Status = 'Active'",
        })

    if "Contact" in tables:
        specs.append({
            "title": "Total Contacts",
            "description": "Number of contacts in the selected database",
            "sql": "SELECT COUNT(*) AS total_contacts FROM Contact",
        })

    if "Actions_Taken" in tables:
        specs.append({
            "title": "Total Actions",
            "description": "Total recorded engagement actions",
            "sql": "SELECT COUNT(*) AS total_actions FROM Actions_Taken",
        })

    deduped = []
    seen = set()
    for spec in specs:
        if spec["title"] not in seen:
            seen.add(spec["title"])
            deduped.append(spec)
    return deduped


def _fallback_insight_specs(selected_tables: Sequence[str]) -> List[Dict[str, str]]:
    specs = []
    tables = set(selected_tables)

    if {"Campaign", "Opportunity"}.issubset(tables):
        specs.append({
            "title": "Top Campaigns by Donations",
            "insight": "Shows which campaigns are driving the most donation value.",
            "sql": (
                "SELECT c.Name AS campaign, IFNULL(SUM(o.AMOUNT), 0) AS total_amount "
                "FROM Campaign c LEFT JOIN Opportunity o ON c.Id = o.CAMPAIGNID "
                "GROUP BY c.Name ORDER BY total_amount DESC LIMIT 8"
            ),
        })

    if {"Contact", "Opportunity"}.issubset(tables):
        specs.append({
            "title": "Donor Distribution by State",
            "insight": "Highlights where the strongest donor concentration exists.",
            "sql": (
                "SELECT c.MailingState AS state, COUNT(DISTINCT o.CONTACTID) AS donors, "
                "IFNULL(SUM(o.AMOUNT), 0) AS total_amount "
                "FROM Contact c JOIN Opportunity o ON c.Id = o.CONTACTID "
                "WHERE c.MailingState IS NOT NULL "
                "GROUP BY c.MailingState ORDER BY total_amount DESC LIMIT 10"
            ),
        })

    if "Opportunity" in tables:
        specs.append({
            "title": "Monthly Donation Trend",
            "insight": "Tracks how donation value changes over time.",
            "sql": (
                "SELECT strftime('%Y-%m', CLOSEDATE) AS month, IFNULL(SUM(AMOUNT), 0) AS total_amount "
                "FROM Opportunity WHERE CLOSEDATE IS NOT NULL "
                "GROUP BY month ORDER BY month LIMIT 12"
            ),
        })

    if {"Campaign", "Actions_Taken"}.issubset(tables):
        specs.append({
            "title": "Actions by Campaign",
            "insight": "Shows which campaigns are driving the most engagement activity.",
            "sql": (
                "SELECT c.Name AS campaign, COUNT(a.ID) AS total_actions "
                "FROM Campaign c LEFT JOIN Actions_Taken a ON c.Id = a.CampaignId "
                "GROUP BY c.Name ORDER BY total_actions DESC LIMIT 8"
            ),
        })

    return specs


def generate_kpis(query: str, db_name: str, selected_tables: Optional[List[str]] = None, max_kpis: int = 4) -> List[Dict]:
    """Generate top business KPIs and include SQL for transparency."""
    allowed_tables, _, _ = _describe_scope(db_name, selected_tables)
    if not allowed_tables:
        return []

    rag_context, source_chunks = _build_rag_context(query, db_name, allowed_tables)
    prompt = _build_kpi_prompt(query, db_name, allowed_tables, rag_context, max_kpis)
    response = safe_ask_llm(prompt, fallback="[]")
    kpi_defs = extract_kpis_from_response(response) or _fallback_kpi_specs(allowed_tables)

    if not kpi_defs:
        kpi_defs = _fallback_kpi_specs(allowed_tables)

    results = []
    for kpi in kpi_defs:
        sql = (kpi.get("sql") or "").strip()
        title = (kpi.get("title") or "KPI").strip()
        description = (kpi.get("description") or "Business KPI").strip()

        if not sql or not _is_sql_allowed(sql, allowed_tables):
            logger.warning("Skipping KPI outside table scope: %s", title)
            continue

        df, error = execute_query(sql, db_name)
        if error or df.empty:
            logger.warning("KPI query failed for %s: %s", title, error)
            continue

        value = _format_sql_result(df)
        if isinstance(value, list):
            logger.warning("Skipping KPI %s because query returned tabular output", title)
            continue

        card = create_kpi_card(title=title, value=value)
        card["description"] = description
        card["sql"] = sql
        card["selected_tables"] = allowed_tables
        card["source_chunks"] = source_chunks
        results.append(convert_to_serializable(card))

        if len(results) >= max_kpis:
            break

    if results:
        return results

    for kpi in _fallback_kpi_specs(allowed_tables):
        if len(results) >= max_kpis:
            break
        sql = kpi["sql"]
        df, error = execute_query(sql, db_name)
        if error or df.empty:
            continue
        card = create_kpi_card(title=kpi["title"], value=_format_sql_result(df))
        card["description"] = kpi["description"]
        card["sql"] = sql
        card["selected_tables"] = allowed_tables
        card["source_chunks"] = source_chunks
        results.append(convert_to_serializable(card))

    return results


def generate_insights(query: str, db_name: str, selected_tables: Optional[List[str]] = None, max_insights: int = 4) -> List[Dict]:
    """Generate insight cards with charts and backing SQL."""
    allowed_tables, _, _ = _describe_scope(db_name, selected_tables)
    if not allowed_tables:
        return []

    rag_context, source_chunks = _build_rag_context(query, db_name, allowed_tables)
    prompt = _build_insight_prompt(query, db_name, allowed_tables, rag_context, max_insights)
    response = safe_ask_llm(prompt, fallback="[]")
    insight_defs = extract_insights_from_response(response) or _fallback_insight_specs(allowed_tables)

    if not insight_defs:
        insight_defs = _fallback_insight_specs(allowed_tables)

    results = []
    for insight in insight_defs:
        sql = (insight.get("sql") or "").strip()
        title = (insight.get("title") or "Insight").strip()
        insight_text = (insight.get("insight") or "Generated analytical insight").strip()

        if not sql or not _is_sql_allowed(sql, allowed_tables):
            logger.warning("Skipping insight outside table scope: %s", title)
            continue

        df, error = execute_query(sql, db_name)
        if error or df.empty:
            logger.warning("Insight query failed for %s: %s", title, error)
            continue

        chart_type = select_chart_type(df, title)
        chart = create_chart(df, chart_type, title)
        results.append({
            "title": title,
            "insight": insight_text,
            "sql": sql,
            "chart_type": chart_type,
            "chart": chart,
            "data": convert_to_serializable(df.head(20).to_dict(orient="records")),
            "selected_tables": allowed_tables,
            "source_chunks": source_chunks,
        })

        if len(results) >= max_insights:
            break

    if results:
        return results

    for insight in _fallback_insight_specs(allowed_tables):
        if len(results) >= max_insights:
            break
        sql = insight["sql"]
        df, error = execute_query(sql, db_name)
        if error or df.empty:
            continue
        chart_type = select_chart_type(df, insight["title"])
        chart = create_chart(df, chart_type, insight["title"])
        results.append({
            "title": insight["title"],
            "insight": insight["insight"],
            "sql": sql,
            "chart_type": chart_type,
            "chart": chart,
            "data": convert_to_serializable(df.head(20).to_dict(orient="records")),
            "selected_tables": allowed_tables,
            "source_chunks": source_chunks,
        })

    return results
