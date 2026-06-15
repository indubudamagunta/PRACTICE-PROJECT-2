"""
Intelligent chart type selection
"""
import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def select_chart_type(df: pd.DataFrame, title: str = "") -> str:
    """
    Intelligently select chart type based on data
    
    Returns:
        chart_type: bar, line, scatter, histogram, pie, table
    """
    if df.empty or len(df.columns) < 2:
        logger.warning("Empty DataFrame or insufficient columns")
        return "table"
    
    # Get column types
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    datetime_cols = df.select_dtypes(include=['datetime64']).columns.tolist()
    
    # Check if first column is datetime
    if datetime_cols and df[datetime_cols[0]].nunique() > 1:
        logger.info("Selecting line chart for time series")
        return "line"
    
    # Check for time-based title
    time_keywords = ['trend', 'over time', 'monthly', 'daily', 'weekly', 'yearly']
    if any(keyword in title.lower() for keyword in time_keywords):
        logger.info("Selecting line chart for time-based analysis")
        return "line"
    
    # Check for distribution
    if len(numeric_cols) == 1 and len(categorical_cols) == 0:
        logger.info("Selecting histogram for distribution")
        return "histogram"
    
    # Check for comparison
    if len(numeric_cols) >= 1 and len(categorical_cols) >= 1:
        num_categories = df[categorical_cols[0]].nunique()
        
        if num_categories <= 10:
            logger.info("Selecting bar chart for categorical comparison")
            return "bar"
        else:
            logger.info("Selecting horizontal bar for many categories")
            return "barh"
    
    # Check for correlation
    if len(numeric_cols) >= 2:
        logger.info("Selecting scatter plot for correlation")
        return "scatter"
    
    # Check for part-to-whole
    if len(numeric_cols) == 1 and len(categorical_cols) == 1:
        if df[categorical_cols[0]].nunique() <= 7:
            logger.info("Selecting pie chart for part-to-whole")
            return "pie"
    
    # Default to table
    logger.info("Using table view as fallback")
    return "table"


def suggest_axes(df: pd.DataFrame, chart_type: str) -> dict:
    """Suggest x and y axes based on chart type"""
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    datetime_cols = df.select_dtypes(include=['datetime64']).columns.tolist()
    
    if chart_type == "line":
        if datetime_cols:
            return {"x": datetime_cols[0], "y": numeric_cols[0] if numeric_cols else None}
        elif categorical_cols:
            return {"x": categorical_cols[0], "y": numeric_cols[0] if numeric_cols else None}
    
    elif chart_type in ["bar", "barh"]:
        if categorical_cols and numeric_cols:
            return {"x": categorical_cols[0], "y": numeric_cols[0]}
    
    elif chart_type == "scatter":
        if len(numeric_cols) >= 2:
            return {"x": numeric_cols[0], "y": numeric_cols[1]}
    
    elif chart_type == "pie":
        if categorical_cols and numeric_cols:
            return {"labels": categorical_cols[0], "values": numeric_cols[0]}
    
    return {"x": df.columns[0], "y": df.columns[1] if len(df.columns) > 1 else None}