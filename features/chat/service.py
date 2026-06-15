"""
Chat service with async support to prevent hanging
"""
import logging
import threading
import time
from typing import Dict, Any, List, Optional

from core.config import RAG_BUILD_TIMEOUT

logger = logging.getLogger(__name__)

# Global retriever cache
_retriever_cache = {}
_retriever_loading = {}


def get_or_create_retriever(db_name: str, timeout: int = RAG_BUILD_TIMEOUT) -> Any:
    """Get or create retriever with timeout and disk persistence"""
    if db_name in _retriever_cache:
        return _retriever_cache[db_name]

    # Check if already loading
    if db_name in _retriever_loading:
        logger.info(f"Retriever for {db_name} is loading, waiting...")
        start_time = time.time()
        sleep_interval = 0.1
        while db_name in _retriever_loading:
            if time.time() - start_time > timeout:
                logger.error(f"Timeout waiting for retriever {db_name}")
                return None
            time.sleep(sleep_interval)
            sleep_interval = min(1.0, sleep_interval * 2)
        return _retriever_cache.get(db_name)

    # Mark as loading
    _retriever_loading[db_name] = True

    try:
        from services.rag.build_service import build_retriever_for_db

        logger.info(f"Building or loading retriever for {db_name}")
        retriever = build_retriever_for_db(db_name, force=False)
        if retriever:
            _retriever_cache[db_name] = retriever
            logger.info(f"Retriever ready for {db_name}")
        else:
            logger.warning(f"No retriever available for {db_name}")
        return retriever

    except Exception as e:
        logger.error(f"Failed to get or create retriever: {e}")
        return None
    finally:
        _retriever_loading.pop(db_name, None)


def _build_chat_visual(dataframe, query: str) -> Optional[Dict[str, Any]]:
    from services.viz.chart_service import create_chart
    from services.viz.viz_selector import select_chart_type

    if dataframe is None or dataframe.empty or len(dataframe.columns) < 2:
        return None
    chart_type = select_chart_type(dataframe, query)
    return create_chart(dataframe, chart_type, query)


def handle_chat_with_timeout(
    query: str,
    db_name: str,
    timeout: int = 30,
    selected_tables: Optional[List[str]] = None,
    include_visuals: bool = True,
) -> Dict[str, Any]:
    """Handle chat request with timeout using thread"""
    result = {"error": "Timeout", "data": [], "insights": None}
    from services.schema.selection import normalize_selected_tables

    allowed_tables = normalize_selected_tables(db_name, selected_tables)
    
    def process():
        nonlocal result
        try:
            # Get retriever
            retriever = get_or_create_retriever(db_name)
            
            if not retriever:
                result = {
                    "query": query,
                    "error": "Retriever not ready. Please try again in a moment.",
                    "data": [],
                    "insights": None
                }
                return
            
            # Run workflow
            from features.chat.workflow import ChatWorkflow
            workflow = ChatWorkflow(retriever, db_name)
            state = workflow.run(query, selected_tables=allowed_tables)

            chart = _build_chat_visual(state.data, query) if include_visuals else None
            answer = state.insights
            if not answer and state.data is not None:
                answer = f"Returned {len(state.data)} rows for your question."
            
            result = {
                "query": query,
                "sql": state.sql,
                "data": state.data.to_dict(orient="records") if state.data is not None else [],
                "data_shape": state.data.shape if state.data is not None else None,
                "insights": state.insights,
                "answer": answer,
                "error": state.error,
                "chart": chart,
                "selected_tables": allowed_tables,
                "source_chunks": state.metadata.get("source_chunks", []),
            }
        except Exception as e:
            logger.error(f"Chat processing failed: {e}")
            result = {
                "query": query,
                "error": str(e),
                "data": [],
                "insights": None,
                "answer": None,
                "chart": None,
                "selected_tables": allowed_tables,
                "source_chunks": [],
            }
    
    # Run in thread with timeout
    thread = threading.Thread(target=process)
    thread.start()
    thread.join(timeout=timeout)
    
    if thread.is_alive():
        logger.error(f"Chat timeout for: {query[:50]}")
        return {
            "query": query,
            "error": "Request timed out. Please try a simpler question.",
            "data": [],
            "insights": None,
            "answer": None,
            "chart": None,
            "selected_tables": allowed_tables,
            "source_chunks": [],
        }
    
    return result


def handle_chat(
    query: str,
    db_name: str,
    timeout: int = 30,
    selected_tables: Optional[List[str]] = None,
    include_visuals: bool = True,
) -> Dict[str, Any]:
    """Handle chat request with timeout"""
    logger.info(f"Processing chat: {query[:50]}... on {db_name}")
    return handle_chat_with_timeout(
        query,
        db_name,
        timeout=timeout,
        selected_tables=selected_tables,
        include_visuals=include_visuals,
    )
