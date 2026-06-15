"""
State management for chat workflow
"""
from typing import Optional, Any
import pandas as pd


class ChatState:
    """Manages chat workflow state"""
    
    def __init__(self):
        self.query: Optional[str] = None
        self.context: Optional[str] = None
        self.sql: Optional[str] = None
        self.data: Optional[pd.DataFrame] = None
        self.error: Optional[str] = None
        self.insights: Optional[str] = None
        self.metadata: dict = {}
    
    def to_dict(self) -> dict:
        """Convert state to dictionary"""
        return {
            "query": self.query,
            "context": self.context[:200] + "..." if self.context and len(self.context) > 200 else self.context,
            "sql": self.sql,
            "data_shape": self.data.shape if self.data is not None else None,
            "error": self.error,
            "insights": self.insights,
        }
    
    def __repr__(self):
        return f"ChatState(query={self.query}, error={self.error})"