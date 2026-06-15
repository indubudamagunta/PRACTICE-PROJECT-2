"""
Dashboard API routes
"""
from flask import request, jsonify, render_template
import logging
from pathlib import Path
from features.dashboard.service import generate_kpis, generate_insights
from services.db.query_cache import invalidate_cache, get_cache_stats
from services.schema.selection import get_table_catalog

logger = logging.getLogger(__name__)


def register_dashboard_feature(app):
    """Register dashboard endpoints"""
    
    # Set template folder if needed
    template_dir = Path(__file__).parent.parent.parent / "web" / "templates"
    if template_dir.exists():
        app.template_folder = str(template_dir)
        logger.info(f"Template folder set to: {template_dir}")
    
    @app.route("/")
    def index():
        """Main dashboard page"""
        try:
            return render_template("dashboard_enhanced.html")
        except Exception as e:
            logger.warning(f"dashboard_enhanced.html not found: {e}")
            try:
                return render_template("dashboard.html")
            except Exception as e2:
                logger.error(f"Neither template found: {e2}")
                return """
                <!DOCTYPE html>
                <html>
                <head><title>Smart Data Crafter</title></head>
                <body>
                    <h1>🤖 Smart Data Crafter</h1>
                    <p>Templates not found. Please ensure web/templates/dashboard.html exists.</p>
                    <p>Run: <code>mkdir -p web/templates && touch web/templates/dashboard.html</code></p>
                </body>
                </html>
                """, 200
    
    @app.route("/chat")
    def chat_page():
        """Chat assistant page"""
        try:
            return render_template("chat.html")
        except Exception as e:
            logger.warning(f"chat.html not found: {e}")
            try:
                return render_template("dashboard_enhanced.html")
            except:
                return """
                <!DOCTYPE html>
                <html>
                <head><title>AI Chat Assistant</title></head>
                <body>
                    <h1>💬 AI Chat Assistant</h1>
                    <p>Chat template not found. Please ensure web/templates/chat.html exists.</p>
                </body>
                </html>
                """, 200
    
    @app.route("/dashboard", methods=["POST"])
    def dashboard_data():
        """Get dashboard data"""
        try:
            data = request.get_json()
            
            if not data:
                return jsonify({"error": "No data provided"}), 400
            
            query = data.get("query", "Analyze overall business performance")
            db_name = data.get("db", "crm_db")
            use_cache = data.get("use_cache", True)
            selected_tables = data.get("selected_tables") or []
            
            logger.info(f"📊 Dashboard request: {query}")
            
            # Generate both KPIs and insights
            kpis = generate_kpis(query, db_name, selected_tables=selected_tables, max_kpis=4)
            insights = generate_insights(query, db_name, selected_tables=selected_tables, max_insights=4)
            
            # Get cache stats for response
            cache_stats = get_cache_stats() if use_cache else None
            
            return jsonify({
                "success": True,
                "query": query,
                "selected_tables": selected_tables,
                "kpis": kpis,
                "insights": insights,
                "counts": {
                    "kpis": len(kpis),
                    "insights": len(insights)
                },
                "cache_stats": cache_stats
            })
        
        except Exception as e:
            logger.error(f"Dashboard endpoint error: {e}", exc_info=True)
            return jsonify({"error": str(e)}), 500
    
    @app.route("/dashboard/kpis", methods=["POST"])
    def dashboard_kpis():
        """Get only KPIs"""
        try:
            data = request.get_json()
            query = data.get("query", "Business overview")
            db_name = data.get("db", "crm_db")
            selected_tables = data.get("selected_tables") or []
            
            kpis = generate_kpis(query, db_name, selected_tables=selected_tables, max_kpis=4)
            return jsonify({"kpis": kpis, "selected_tables": selected_tables})
        except Exception as e:
            logger.error(f"KPIs endpoint error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/dashboard/insights", methods=["POST"])
    def dashboard_insights():
        """Get only insights"""
        try:
            data = request.get_json()
            query = data.get("query", "Business analysis")
            db_name = data.get("db", "crm_db")
            selected_tables = data.get("selected_tables") or []
            
            insights = generate_insights(query, db_name, selected_tables=selected_tables, max_insights=4)
            return jsonify({"insights": insights, "selected_tables": selected_tables})
        except Exception as e:
            logger.error(f"Insights endpoint error: {e}")
            return jsonify({"error": str(e)}), 500

    @app.route("/dashboard/tables", methods=["GET"])
    def dashboard_tables():
        """List tables and lightweight metadata for UI selection."""
        try:
            db_name = request.args.get("db", "crm_db")
            return jsonify({
                "success": True,
                "db": db_name,
                "tables": get_table_catalog(db_name),
            })
        except Exception as e:
            logger.error(f"Tables endpoint error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/dashboard/cache", methods=["GET"])
    def dashboard_cache_stats():
        """Get cache statistics"""
        try:
            from services.db.query_cache import get_cache_stats
            stats = get_cache_stats()
            return jsonify({
                "success": True,
                "stats": stats
            })
        except Exception as e:
            logger.error(f"Cache stats error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/clear-cache", methods=["POST"])
    def clear_cache():
        """Clear query cache"""
        try:
            from services.db.query_cache import invalidate_cache
            invalidate_cache()
            logger.info("Cache cleared by user request")
            return jsonify({
                "success": True,
                "message": "Cache cleared successfully"
            })
        except Exception as e:
            logger.error(f"Clear cache error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/health", methods=["GET"])
    def health_check():
        """Health check endpoint"""
        try:
            from services.db.engine import list_databases
            from services.db.query_cache import get_cache_stats
            
            databases = list_databases()
            cache_stats = get_cache_stats()
            
            return jsonify({
                "status": "healthy",
                "version": "2.0.0",
                "databases": databases,
                "cache": cache_stats,
                "templates": {
                    "dashboard": "dashboard_enhanced.html",
                    "chat": "chat.html"
                }
            })
        except Exception as e:
            return jsonify({
                "status": "unhealthy",
                "error": str(e)
            }), 500
