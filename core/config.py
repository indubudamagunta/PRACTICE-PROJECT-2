"""
Configuration management
"""
import os
from pathlib import Path
from dotenv import load_dotenv

#Load environment variables
load_dotenv()

#Get project root - this is where the app is running from 
PROJECT_ROOT = Path(__file__).parent.parent.absolute()

#Use relative paths from project root
DATABASES_DIR = os.getenv("DATABASES_DIR", str(PROJECT_ROOT / "data" / "databases"))
LOGS_DIR = os.getenv("LOGS_DIR", str(PROJECT_ROOT / "data" / "logs"))
METADATA_DIR = os.getenv("METADATA_DIR", str(DATABASES_DIR))

# Make paths absolute
DATABASES_DIR = str(Path(DATABASES_DIR).absolute())
LOGS_DIR = str(Path(LOGS_DIR).absolute())
METADATA_DIR = str(Path(METADATA_DIR).absolute())

# LLM Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

# Model Configuration
DEFAULT_LLM_MODEL = os.getenv("DEFAULT_LLM_MODEL", "llama-3.3-70b-versatile")
EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "hash")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "8"))
EMBEDDING_THREADS = int(os.getenv("EMBEDDING_THREADS", "1"))
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))
RAG_BUILD_TIMEOUT = int(os.getenv("RAG_BUILD_TIMEOUT", "300"))

# RAG Configuration
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "5"))
RAG_CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "500"))
RAG_ENABLE_RERANKING = os.getenv("RAG_ENABLE_RERANKING", "false").lower() == "true"
RAG_CACHE_DIR = os.getenv("RAG_CACHE_DIR", str(PROJECT_ROOT / "data" / "rag_cache"))
RAG_CACHE_DIR = str(Path(RAG_CACHE_DIR).absolute())

# Cache Configuration
CACHE_SIZE = int(os.getenv("CACHE_SIZE", "100"))


def setup_config() -> None:
    """Setup configuration directories"""
    print(f"📁 Project Root: {PROJECT_ROOT}")
    print(f"📁 Databases Dir: {DATABASES_DIR}")
    print(f"📁 Logs Dir: {LOGS_DIR}")
    
    # Create required directories
    os.makedirs(DATABASES_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    os.makedirs(RAG_CACHE_DIR, exist_ok=True)
    
    # Check if database exists
    db_path = Path(DATABASES_DIR) / "crm_db" / "crm_db.db"
    if not db_path.exists():
        print(f"⚠️ Database not found at: {db_path}")
        print("   Please run: python scripts/create_sample_crm_db.py")
    else:
        print(f"✅ Database found at: {db_path}")
