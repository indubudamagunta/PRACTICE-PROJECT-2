"""
SQL query execution with caching
"""
import pandas as pd
import logging
from functools import lru_cache
from typing import Tuple
from sqlalchemy import text
from services.db.engine import get_engine
from services.db.sql_rewriter import rewrite_sql
from core.config import CACHE_SIZE

logger = logging.getLogger(__name__)


@lru_cache(maxsize=CACHE_SIZE)
def cached_query(query: str, db_name: str) -> Tuple[pd.DataFrame, str]:
    """Cached version of query execution"""
    return _execute_query_impl(query, db_name)


def _execute_query_impl(query: str, db_name: str) -> Tuple[pd.DataFrame, str]:
    """Internal query execution"""
    try:
        rewritten_query = rewrite_sql(query, db_name=db_name)
        logger.info(f"Executing SQL on {db_name}: {rewritten_query[:100]}...")
        
        engine = get_engine(db_name)
        with engine.connect() as conn:
            # Use text() for SQLAlchemy 2.0 compatibility
            result = conn.execute(text(rewritten_query))
            
            # Fetch results and convert to DataFrame
            rows = result.fetchall()
            columns = result.keys()
            
            df = pd.DataFrame(rows, columns=columns)
        
        logger.info(f"✅ Query success: {len(df)} rows, {len(df.columns)} columns")
        return df, None
    except Exception as e:
        logger.error(f"Query failed: {str(e)}")
        return pd.DataFrame(), str(e)


def execute_query(query: str, db_name: str, use_cache: bool = True) -> Tuple[pd.DataFrame, str]:
    """Execute SQL query with optional caching"""
    if use_cache:
        return cached_query(query, db_name)
    return _execute_query_impl(query, db_name)


def clear_query_cache():
    """Clear the query cache"""
    cached_query.cache_clear()
    logger.info("Query cache cleared")
