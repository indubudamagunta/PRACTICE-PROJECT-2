"""
Chat workflow orchestration
"""
import logging
from typing import Any
from core.state import ChatState
from features.chat.nodes import (
    retrieve_context,
    generate_sql,
    execute_sql,
    retry_sql,
    generate_insights,
)

logger = logging.getLogger(__name__)


class ChatWorkflow:
    """Orchestrates the chat processing workflow"""
    
    def __init__(self, retriever: Any, db_name: str, max_retries: int = 1):
        self.retriever = retriever
        self.db_name = db_name
        self.max_retries = max_retries
    
    def run(self, query: str, selected_tables=None) -> ChatState:
        """Execute the complete workflow"""
        logger.info(f"🚀 Starting workflow for: {query[:50]}...")
        
        state = ChatState()
        state.query = query
        state.metadata["db_name"] = self.db_name
        state.metadata["selected_tables"] = selected_tables or []
        
        try:
            # Step 1: RAG retrieval
            state = retrieve_context(state, self.retriever)
            
            # Step 2: SQL generation
            state = generate_sql(state)
            
            # Step 3: Execute with retries
            retry_count = 0
            while retry_count <= self.max_retries:
                state = execute_sql(state, self.db_name)
                
                if not state.error:
                    break
                
                if retry_count < self.max_retries:
                    logger.info(f"Retry attempt {retry_count + 1}/{self.max_retries}")
                    state = retry_sql(state)
                retry_count += 1
            
            # Step 4: Generate insights
            if not state.error:
                state = generate_insights(state)
            
        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            state.error = str(e)
        
        logger.info(f"✅ Workflow complete. Error: {state.error is None}")
        return state
