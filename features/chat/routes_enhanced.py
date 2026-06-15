"""
Enhanced chat API routes with timeout handling
"""
from flask import request, jsonify
import json
import logging

# RAG-based service (preferred for production)
from features.chat.service import handle_chat
from services.schema.selection import get_table_catalog

logger = logging.getLogger(__name__)


def register_chat_feature(app):
    """Register chat endpoints"""
    
    @app.route("/chat", methods=["POST"])
    def chat():
        """Process chat query with timeout"""
        try:
            data = request.get_json()
            
            if not data:
                return jsonify({"error": "No data provided"}), 400
            
            query = data.get("query")
            db_name = data.get("db", "crm_db")
            selected_tables = data.get("selected_tables") or []
            
            if not query:
                return jsonify({"error": "Query is required"}), 400
            
            logger.info(f"💬 Chat request: {query[:50]}...")
            
            # Call chat handler (has built-in timeout)
            result = handle_chat(
                query,
                db_name,
                timeout=25,
                selected_tables=selected_tables,
                include_visuals=True,
            )
            
            return jsonify(result)
        
        except Exception as e:
            logger.error(f"Chat endpoint error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/chat/health", methods=["GET"])
    def chat_health():
        """Chat service health check"""
        return jsonify({
            "status": "healthy",
            "service": "chat",
            "using_simple_service": False
        })

    @app.route("/chat/tables", methods=["GET"])
    def chat_tables():
        """List tables and columns for the chat assistant UI."""
        db_name = request.args.get("db", "crm_db")
        return jsonify({"db": db_name, "tables": get_table_catalog(db_name)})

    @app.route("/databases", methods=["GET"])
    def list_databases_route():
        """List available databases for the dashboard and chat UIs."""
        from services.db.engine import list_databases

        return jsonify({"databases": list_databases()})
