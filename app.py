"""
Primary application entry point.

This is the canonical app launcher for the project. It includes the
HTML templates, authentication, dashboard, enhanced chat routes, and
background RAG warmup.
"""
import os
import sys
import threading
from pathlib import Path

from flask import Flask
from flask_cors import CORS

sys.path.insert(0, str(Path(__file__).parent))

from core.auth import create_default_admin, init_auth
from core.config import setup_config
from core.logger import setup_logger
from core.validation import validate_environment
from features.auth.routes import register_auth_feature
from features.chat.routes_enhanced import register_chat_feature
from features.dashboard.routes import register_dashboard_feature


setup_config()
logger = setup_logger()


def preload_rag() -> None:
    """Pre-load the default database retriever in the background."""
    logger.info("Pre-loading RAG components in background...")
    try:
        from features.chat.service import get_or_create_retriever

        retriever = get_or_create_retriever("crm_db")
        if retriever:
            logger.info("RAG components pre-loaded successfully")
        else:
            logger.warning("RAG pre-load failed")
    except Exception as exc:  # pragma: no cover - defensive startup logging
        logger.error(f"RAG pre-load error: {exc}")


def create_app() -> Flask:
    """Application factory."""
    app = Flask(__name__)

    template_dir = Path(__file__).parent / "web" / "templates"
    if template_dir.exists():
        app.template_folder = str(template_dir)

    CORS(app)

    secret_key = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
    init_auth(secret_key)
    create_default_admin()

    try:
        validate_environment()
    except Exception as exc:
        logger.error(f"Environment validation failed: {exc}")
        sys.exit(1)

    register_auth_feature(app)
    register_chat_feature(app)
    register_dashboard_feature(app)

    @app.route("/health")
    def health():
        return {
            "status": "healthy",
            "version": "2.0.0",
            "rag_ready": True,
        }

    thread = threading.Thread(target=preload_rag)
    thread.daemon = True
    thread.start()

    logger.info("Application initialized successfully")
    return app


def main() -> None:
    """Run the development server."""
    app = create_app()
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("DEBUG", "True").lower() == "true"

    print("\n" + "=" * 60)
    print("Smart Data Crafter Analytics")
    print("=" * 60)
    print(f"URL: http://localhost:{port}")
    print("Login: admin / admin123")
    print("RAG components loading in background...")
    print("First request may take 10-20 seconds")
    print("=" * 60 + "\n")

    app.run(host="0.0.0.0", port=port, debug=debug)


if __name__ == "__main__":
    main()
