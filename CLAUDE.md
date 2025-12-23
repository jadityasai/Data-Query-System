# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Multi-Table Natural Language Data Query System - a web app that allows users to upload Excel files and query data using natural language. Uses LLMs for schema inference and query generation, with ChromaDB for three-level semantic search.

## Commands

### Start Backend (Flask API)
```bash
python -m backend.routes
```
Runs on http://localhost:5000

### Start Frontend (Streamlit)
```bash
streamlit run frontend/streamlit_app.py
```
Runs on http://localhost:8501

### Install Dependencies
```bash
pip install -r requirements.txt
```

## Architecture

### Component Flow
```
Streamlit Frontend → Flask API → MongoDB Atlas (data) + ChromaDB (embeddings) → LLM Service
```

### Backend Modules (`backend/`)

| Module | Purpose | Singleton |
|--------|---------|-----------|
| `config.py` | Environment config from `.env` | `config` |
| `database.py` | MongoDB Atlas operations, automatic date string conversion | `db` |
| `session_manager.py` | Persistent sessions stored in MongoDB Atlas `_sessions` collection | `session_manager` |
| `table_manager.py` | Table CRUD, description updates | `table_manager` |
| `embedding_service.py` | OpenAI text-embedding-3-large | `embedding_service` |
| `vector_store.py` | ChromaDB with 3 collections per session | `vector_store` |
| `llm_service.py` | Gemini/OpenAI/Claude for schema inference & query generation | `llm_service` |
| `data_loader.py` | Excel processing pipeline (10 steps) | `data_loader` |
| `routes.py` | Flask REST API endpoints | `app` |

### ChromaDB Collections (per session)
- `tables_{session_id}` - Table-level embeddings with descriptions
- `columns_{session_id}` - Column-level embeddings with semantic hints
- `values_{session_id}` - Unique values per column (up to 10 values each)

### Upload Pipeline (`data_loader.py:process_upload`)
1. Read Excel → 2. LLM schema inference → 3. Apply schema → 4. Convert to documents → 5. Create table entry → 6. Create ChromaDB collections → 7. Load to MongoDB Atlas → 8. Embed table → 9. Embed columns → 10. Embed values

### Query Pipeline (`llm_service.py:generate_query`)
1. Two-level search (tables → columns) → 2. Retrieve values for selected columns → 3. Build context (tables + columns + values) → 4. LLM generates MongoDB query → 5. Execute with date conversion

## Key Implementation Details

### Date Handling
`database.py:_convert_dates_in_query()` recursively converts date strings to Python datetime objects before MongoDB execution. Supports:
- ISO 8601: `"2025-12-01T00:00:00Z"`
- Space-separated: `"2025-12-01 00:00:00"`
- Wrapper formats: `datetime("...")`, `ISODate("...")`

### Singleton Pattern
All services use module-level singleton instances. Import directly:
```python
from .database import db
from .llm_service import llm_service
```

### Session Persistence
Sessions stored in MongoDB Atlas `_sessions` collection, survive server restarts. Table data stored in `{session_id}_{table_name}` collections.

### Description Editing
When descriptions are edited via API, `vector_store.update_table_embedding()` or `update_column_embedding()` re-embeds the content in ChromaDB.

### Semantic Hints
`vector_store.py:_get_semantic_hints()` adds domain hints (e.g., "cost", "date", "carrier") to column embeddings for better search relevance.

## Environment Variables

Required in `.env`:
- `OPENAI_API_KEY` - Required for embeddings
- `GOOGLE_API_KEY` - Default LLM provider (Gemini)
- `MONGODB_URI` - MongoDB Atlas connection string (mongodb+srv://...)
- `MONGODB_DATABASE` - Database name (default: `shipment_query_db`)

Optional:
- `ANTHROPIC_API_KEY` - Enable Claude as LLM option
- `TOP_K_TABLES` - Tables to retrieve (default: 5)
- `TOP_K_COLUMNS` - Columns to retrieve (default: 10)

## API Endpoints

### Core Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/sessions` | GET | List all sessions |
| `/api/session` | POST/GET/DELETE | Create/get/delete session |
| `/api/upload` | POST | Upload Excel file |
| `/api/tables` | GET | List tables in session |
| `/api/query` | POST | Execute natural language query |
| `/api/schema/<id>` | GET | Get table schema |

### Description Updates
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/tables/<id>/description` | PUT | Update table description |
| `/api/tables/<id>/column/<name>/description` | PUT | Update column description |

### Admin
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/admin/clear-all` | DELETE | Clear all data (MongoDB Atlas + ChromaDB + files) |
