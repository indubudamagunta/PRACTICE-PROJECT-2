"""
Chart creation and formatting with numpy type handling
"""
import plotly.express as px
import logging
import pandas as pd
import numpy as np
import json
from typing import Optional, Dict, Any
from services.viz.viz_selector import select_chart_type, suggest_axes

logger = logging.getLogger(__name__)


def convert_to_serializable(obj):
    """Convert numpy/pandas types to Python native types"""
    if isinstance(obj, (np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    elif isinstance(obj, (np.float64, np.float32, np.float16)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


def create_chart(df: pd.DataFrame, chart_type: str, title: str = "") -> Optional[Dict[str, Any]]:
    """
    Create chart and return as JSON-serializable dict
    """
    if df.empty:
        logger.warning("Cannot create chart from empty DataFrame")
        return None
    
    logger.info(f"Creating {chart_type} chart: {title}")
    
    try:
        axes = suggest_axes(df, chart_type)
        
        if chart_type == "bar":
            fig = px.bar(df, x=axes.get("x"), y=axes.get("y"), title=title)
        elif chart_type == "barh":
            fig = px.bar(df, x=axes.get("y"), y=axes.get("x"), title=title, orientation='h')
        elif chart_type == "line":
            fig = px.line(df, x=axes.get("x"), y=axes.get("y"), title=title)
        elif chart_type == "scatter":
            fig = px.scatter(df, x=axes.get("x"), y=axes.get("y"), title=title)
        elif chart_type == "histogram":
            fig = px.histogram(df, x=df.columns[0], title=title)
        elif chart_type == "pie":
            fig = px.pie(df, names=axes.get("labels"), values=axes.get("values"), title=title)
        else:
            # Table view - convert numpy types
            data_records = []
            for record in df.head(20).to_dict("records"):
                data_records.append({k: convert_to_serializable(v) for k, v in record.items()})
            return {"type": "table", "data": data_records}
        
        # Convert plotly figure to JSON with type handling
        fig_json = fig.to_json()
        fig_dict = json.loads(fig_json)
        
        return {
            "type": chart_type,
            "title": title,
            "data": fig_dict,
        }
    
    except Exception as e:
        logger.error(f"Chart creation failed: {e}")
        return None


def create_kpi_card(title: str, value: Any, trend: Optional[float] = None) -> Dict[str, Any]:
    """Create KPI card data with type conversion"""
    # Convert value to native Python type
    value = convert_to_serializable(value)
    
    card = {
        "title": title,
        "value": value,
    }
    
    if trend is not None:
        trend = convert_to_serializable(trend)
        card["trend"] = trend
        card["trend_direction"] = "up" if trend > 0 else "down" if trend < 0 else "flat"
    
    return card