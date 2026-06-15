"""
LangGraph-style workflow nodes
"""
import logging
from typing import Any
from core.state import ChatState
from services.llm.client import ask_llm
from services.llm.safe_llm import safe_ask_llm
from services.db.sql_rewriter import rewrite_sql
from services.db.executor import execute_query
from services.llm.retry import retry_sql_generation
from services.schema.selection import build_retrieval_query

logger = logging.getLogger(__name__)


def retrieve_context(state: ChatState, retriever: Any) -> ChatState:
    """Retrieve relevant context using RAG"""
    logger.info("🔍 Retrieving RAG context")
    
    if not retriever:
        logger.warning("No retriever provided")
        state.context = "No context available"
        return state
    
    try:
        selected_tables = state.metadata.get("selected_tables") or []
        retrieval_query = build_retrieval_query(state.query, selected_tables)
        docs = retriever.retrieve(retrieval_query, k=5)
        state.context = "\n\n".join(docs) if docs else "No relevant context found"
        state.metadata["source_chunks"] = docs[:3] if docs else []
        logger.info(f"Retrieved {len(docs)} context documents")
    except Exception as e:
        logger.error(f"Context retrieval failed: {e}")
        state.context = "Error retrieving context"
        state.metadata["source_chunks"] = []
    
    return state


def generate_sql(state: ChatState) -> ChatState:
    """Generate SQL from query and context"""
    logger.info("🧠 Generating SQL")
    
    selected_tables = state.metadata.get("selected_tables") or []
    scope_text = (
        f"Only use these tables: {', '.join(selected_tables)}"
        if selected_tables else
        "All available tables are in scope."
    )
    prompt = f"""
You are a SQLite expert. Generate a SQL query based on the following:

CONTEXT (use this to understand the database):
{state.context}

TABLE SCOPE:
{scope_text}

USER QUESTION:
{state.query}

REQUIREMENTS:
- Use ONLY tables and columns mentioned in the context
- If a table scope is provided, stay inside that scope
- Ensure SQLite compatibility
- Return ONLY the SQL query, no explanations
- Use proper JOINs when needed
- Include appropriate WHERE clauses for filtering
- Use LIMIT for large result sets

SQL QUERY:
"""
    
    try:
        generated_sql = safe_ask_llm(prompt, fallback="SELECT * FROM Contact LIMIT 10")
        state.sql = rewrite_sql(
            generated_sql,
            db_name=state.metadata.get("db_name"),
        )
        logger.info(f"Generated SQL: {state.sql[:100]}...")
    except Exception as e:
        logger.error(f"SQL generation failed: {e}")
        state.error = f"SQL generation failed: {e}"
    
    return state


def execute_sql(state: ChatState, db_name: str) -> ChatState:
    """Execute SQL query"""
    logger.info("⚙️ Executing SQL")
    
    if not state.sql:
        state.error = "No SQL to execute"
        return state
    
    try:
        df, error = execute_query(state.sql, db_name)
        
        if error:
            state.error = error
            logger.warning(f"SQL execution failed: {error}")
        else:
            state.data = df
            state.error = None
            logger.info(f"Query executed: {len(df)} rows")
    
    except Exception as e:
        logger.error(f"Execution error: {e}")
        state.error = str(e)
    
    return state


def retry_sql(state: ChatState) -> ChatState:
    """Retry SQL generation after error"""
    if state.error and state.sql:
        logger.warning(f"🔁 Retrying SQL due to error: {state.error}")
        
        try:
            new_sql = retry_sql_generation(
                state.sql,
                state.error,
                db_name=state.metadata.get("db_name"),
                selected_tables=state.metadata.get("selected_tables"),
                context=state.context or "",
            )
            if new_sql != state.sql:
                state.sql = new_sql
                state.error = None  # Clear error for retry
                logger.info("SQL retry successful")
        except Exception as e:
            logger.error(f"SQL retry failed: {e}")
    
    return state


def generate_insights(state: ChatState) -> ChatState:
    """Generate insights from data"""
    logger.info("📊 Generating insights")
    
    if state.data is None or state.data.empty:
        state.insights = "No data available to generate insights"
        return state
    
    # Prepare data summary
    data_preview = state.data.head(20).to_string()
    data_stats = f"Shape: {state.data.shape}, Columns: {list(state.data.columns)}"
    
    prompt = f"""
You are writing for a business dashboard user.

Generate a concise executive summary from this data.

Data Preview:
{data_preview}

Statistics:
{data_stats}

Original Question:
{state.query}

Requirements:
- Keep the response under 180 words
- Use 3 short bullet points maximum
- Focus on the strongest business findings first
- Include concrete numbers when possible
- End with one short recommended action
- Do not include markdown tables
- Do not include Python code
- Do not repeat the SQL
- Do not mention retrieved context, JSON, tokens, or technical internals
"""
    
    try:
        state.insights = safe_ask_llm(prompt, fallback="Unable to generate insights")
        logger.info("Insights generated successfully")
    except Exception as e:
        logger.error(f"Insight generation failed: {e}")
        state.insights = "Error generating insights"
    
    return state
