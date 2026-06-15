# Smart Data Crafter Analytics

An AI-powered business analytics platform built with Flask, SQLite, FAISS, and Groq API.

## What It Does
- Select a SQLite database and scope analysis to specific tables
- Generate KPI cards backed by real SQL execution
- Generate insight visuals with interactive Plotly charts
- Ask business questions in natural language via Chat Assistant
- Every result shows the exact SQL used for full transparency

## Tech Stack
- Flask — Web framework
- SQLite + SQLAlchemy — Database layer
- FAISS — Vector similarity search
- Groq API — LLM for SQL generation and summarization
- Plotly — Interactive charts
- PyJWT — Authentication

## Setup

### 1. Clone the repository
\```
git clone https://github.com/indubudamagunta/PRACTICE-PROJECT-2.git
cd PRACTICE-PROJECT-2
\```

### 2. Create virtual environment
\```
python -m venv .venv
.venv\Scripts\Activate.ps1
\```

### 3. Install dependencies
\```
pip install -r requirements.txt
\```

### 4. Configure environment
\```
cp .env.example .env
\```
Add your Groq API key inside `.env`

### 5. Create sample database
\```
python scripts/create_sample_crm_db.py
\```

### 6. Generate database assets
\```
python scripts/generate_db_assets.py --db-name crm_db --db-path data/databases/crm_db/crm_db.db --business-context-file data/databases/crm_db/business_context.txt --overwrite
\```

### 7. Build vector store
\```
python scripts/build_vector_store.py --db crm_db --force
\```

### 8. Run the app
\```
python app.py
\```

### 9. Open in browser
- Dashboard: http://127.0.0.1:5000
- Chat Assistant: http://127.0.0.1:5000/chat
- Health Check: http://127.0.0.1:5000/health

## Project Structure
\```
Smart_Data_Crafter/
├── app.py                    # Main entry point
├── app_enhanced.py           # Compatibility wrapper
├── core/                     # Config, auth, logging, state
├── features/                 # Dashboard and chat features
├── services/                 # DB, RAG, LLM, viz layers
├── scripts/                  # Setup and build tools
├── web/templates/            # HTML templates
├── data/databases/           # Database assets
├── DEVELOPMENT_FLOW.txt      # Complete development guide
└── requirements.txt          # Dependencies
\```

## Default Login
\```
Username: admin
Password: admin123
\```

## Notes
- Select only relevant tables to keep token usage efficient
- Rebuild vector store only when database or context changes
- Complex multi-part questions work best when split into focused single questions
- DEVELOPMENT_FLOW.txt contains the complete step-by-step implementation guide