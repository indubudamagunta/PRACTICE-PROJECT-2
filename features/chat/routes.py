"""
Chat API routes
"""
from flask import request, jsonify, Response
import json
import logging
from features.chat.service import handle_chat
from services.schema.selection import get_table_catalog

logger = logging.getLogger(__name__)


def register_chat_feature(app):
    """Register chat endpoints"""
    
    @app.route("/chat", methods=["POST"])
    def chat():
        """Process chat query"""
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
            
            result = handle_chat(query, db_name, selected_tables=selected_tables, include_visuals=True)
            
            return jsonify(result)
        
        except Exception as e:
            logger.error(f"Chat endpoint error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/chat/stream", methods=["POST"])
    def chat_stream():
        """Stream chat response"""
        def generate():
            data = request.get_json()
            if not data:
                yield "data: " + json.dumps({"error": "No data provided"}) + "\n\n"
                return
            
            query = data.get("query")
            db_name = data.get("db", "crm_db")
            selected_tables = data.get("selected_tables") or []
            
            # Simple streaming implementation
            result = handle_chat(query, db_name, selected_tables=selected_tables, include_visuals=True)
            yield "data: " + json.dumps(result) + "\n\n"
        
        return Response(generate(), mimetype="text/event-stream")
    
    @app.route("/databases", methods=["GET"])
    def list_databases_route():
        """List available databases"""
        from services.db.engine import list_databases
        return jsonify({"databases": list_databases()})

    @app.route("/chat/tables", methods=["GET"])
    def chat_tables():
        """List tables and columns for the chat assistant UI."""
        db_name = request.args.get("db", "crm_db")
        return jsonify({"db": db_name, "tables": get_table_catalog(db_name)})
