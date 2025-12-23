# Natural Language Data Query System

A web application that allows users to upload Excel files and query their data using natural language. The system uses LLMs (Gemini, OpenAI, Claude) to understand queries and generate MongoDB queries, with ChromaDB for three-level semantic search.

## Features

- **Multi-file Upload**: Upload multiple Excel files as separate tables
- **LLM Schema Inference**: Automatically detect data types and generate descriptions using AI
- **Editable Descriptions**: Modify table and column descriptions with automatic re-embedding
- **Natural Language Queries**: Ask questions in plain English
- **Three-Level Semantic Search**: Find relevant tables, columns, and values using vector embeddings
- **Multiple LLM Support**: Choose between Gemini (default), OpenAI, or Claude
- **Persistent Sessions**: Sessions stored in MongoDB for cross-restart persistence
- **Session Management**: Create, rename, delete, and switch between sessions
- **Admin Controls**: Clear all data with one click

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Streamlit     │────▶│   Flask API     │────▶│  MongoDB Atlas  │
│   (Frontend)    │     │   (Backend)     │     │  (Cloud DB)     │
└─────────────────┘     └────────┬────────┘     └─────────────────┘
                                 │
                        ┌────────┴────────┐
                        │    ChromaDB     │
                        │ (Vector Search) │
                        │                 │
                        │ 3 Collections:  │
                        │ - tables_{id}   │
                        │ - columns_{id}  │
                        │ - values_{id}   │
                        └────────┬────────┘
                                 │
                        ┌────────┴────────┐
                        │   LLM Service   │
                        │ Gemini/OpenAI/  │
                        │    Claude       │
                        └─────────────────┘
```

## Data Flow

### Upload Flow
```
Excel File → Read & Extract Samples → LLM Schema Inference → Apply Schema
    ↓
Store in MongoDB → Embed Table in ChromaDB → Embed Columns → Embed Values
```

### Query Flow
```
Natural Language Query
    ↓
Two-Level Semantic Search (Tables → Columns)
    ↓
Retrieve Possible Values for Selected Columns
    ↓
Build Context (Tables + Columns + Values)
    ↓
LLM Generates MongoDB Query
    ↓
Execute Query → Return Results
```

## Prerequisites

- Python 3.13.9
- MongoDB Atlas account (cloud-hosted MongoDB)
- API keys for:
  - OpenAI (required for embeddings)
  - Google Gemini (recommended, default LLM)
  - Anthropic Claude (optional)

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd CloudLeep-Task
```

### 2. Create virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file with your configuration:

```env
# Required - OpenAI API Key (used for embeddings)
OPENAI_API_KEY=sk-your-openai-api-key

# Required - Google Gemini (default LLM for schema inference and queries)
GOOGLE_API_KEY=your-google-api-key

# Optional - Anthropic Claude
ANTHROPIC_API_KEY=sk-ant-your-anthropic-api-key

# MongoDB Atlas Configuration
MONGODB_URI=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority&appName=YourApp
MONGODB_DATABASE=shipment_query_db

# Flask Configuration
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
FLASK_DEBUG=true

# Retrieval Configuration
TOP_K_TABLES=5
TOP_K_COLUMNS=10
```

**Important: MongoDB Atlas Setup**

1. Create a free cluster at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Go to **Database Access** → Create a database user with read/write permissions
3. Go to **Network Access** → Add your IP address (or `0.0.0.0/0` for development)
4. Go to **Database** → Click **Connect** → Choose **Drivers** → Copy the connection string
5. Replace the `MONGODB_URI` in `.env` with your connection string:
   - Replace `<username>` with your database username
   - Replace `<password>` with your database password
   - Keep the query parameters (`?retryWrites=true&w=majority`)

## Running the Application

### 1. Start the Backend (Flask API)

```bash
python -m backend.routes
```

The API will be available at `http://localhost:5000`

### 2. Start the Frontend (Streamlit)

In a new terminal:

```bash
streamlit run frontend/streamlit_app.py
```

The UI will be available at `http://localhost:8501`

## Usage

### 1. Session Management

- **Create Session**: Click "Create New Session" in the sidebar
- **Select Session**: Use the dropdown to switch between existing sessions
- **Rename Session**: Expand "Rename Session" in the sidebar
- **Delete Session**: Click "Delete Session" button

### 2. Upload Excel Files

- Select an Excel file (.xlsx)
- Optionally provide a custom table name
- Choose LLM provider for schema inference
- Click "Upload & Process"

The system will:
1. Read the Excel file and extract samples
2. Use LLM to infer data types and generate descriptions
3. Apply schema and store data in MongoDB
4. Create embeddings in ChromaDB (tables, columns, values)

### 3. View & Edit Tables

Each uploaded table displays:
- **Table Description**: AI-generated description (editable)
- **Column Schema**: Column names, types, formats, and descriptions
- **Edit Column Descriptions**: Click to modify individual column descriptions

When descriptions are edited:
1. Updates are saved to MongoDB session
2. Embeddings are re-generated in ChromaDB
3. Semantic search uses updated descriptions

### 4. Query Your Data

- Select your preferred LLM provider
- Enter a natural language question
- Click "Execute Query"

**Sample Queries:**
- "How many shipments were created this month?"
- "Show total shipment cost for the current month"
- "Provide a cost analysis of shipments grouped by status"
- "List the top 5 most expensive shipments"
- "Show shipments created in the last 7 days"

### 5. Admin: Clear All Data

In the sidebar under "Admin" > "Danger Zone":
1. Check the confirmation checkbox
2. Click "Clear All Data"

This deletes:
- All sessions from MongoDB
- All data collections from MongoDB
- All ChromaDB embeddings
- All uploaded files

## Project Structure

```
CloudLeep-Task/
├── backend/
│   ├── __init__.py
│   ├── config.py              # Configuration management
│   ├── database.py            # MongoDB Atlas operations + date conversion
│   ├── session_manager.py     # Persistent session handling (MongoDB)
│   ├── table_manager.py       # Table & description management
│   ├── embedding_service.py   # OpenAI embeddings
│   ├── vector_store.py        # ChromaDB operations (3 collections)
│   ├── llm_service.py         # LLM integration + query generation
│   ├── data_loader.py         # Excel processing pipeline
│   └── routes.py              # Flask API endpoints
├── frontend/
│   └── streamlit_app.py       # Streamlit UI (single page layout)
├── uploads/                   # Uploaded files (per session)
├── chroma_db/                 # ChromaDB persistent storage
├── .env                       # Environment variables
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## API Endpoints

### Session Management
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/sessions` | GET | List all sessions |
| `/api/session` | POST | Create new session |
| `/api/session` | GET | Get session info |
| `/api/session` | DELETE | Delete session |
| `/api/session/rename` | PUT | Rename session |

### Table Management
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/upload` | POST | Upload Excel file |
| `/api/tables` | GET | List all tables |
| `/api/tables/<id>` | GET | Get table details |
| `/api/tables/<id>` | DELETE | Delete table |
| `/api/tables/<id>/rename` | PUT | Rename table |
| `/api/schema/<id>` | GET | Get table schema |

### Description Updates
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/tables/<id>/description` | PUT | Update table description |
| `/api/tables/<id>/column/<name>/description` | PUT | Update column description |

### Query Execution
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/query` | POST | Execute NL query |
| `/api/relevant-columns` | POST | Debug: Get relevant columns |
| `/api/providers` | GET | Get available LLMs |

### Admin
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/admin/clear-all` | DELETE | Clear all data |

## How It Works

### Schema Inference
When you upload an Excel file:
1. Extract column names and sample values (first 5 non-null)
2. Send to LLM with prompt for type inference
3. LLM returns: data types, formats, descriptions, and table description
4. Apply schema during data conversion and MongoDB insertion

### Three-Level Semantic Search
ChromaDB stores three collections per session:

1. **Tables Collection** (`tables_{session_id}`)
   - Table name, description, column summary
   - Used for initial table relevance matching

2. **Columns Collection** (`columns_{session_id}`)
   - Column name, type, format, description, semantic hints
   - Used for finding relevant columns within selected tables

3. **Values Collection** (`values_{session_id}`)
   - Unique values for each column (up to 10)
   - Retrieved for selected columns and sent to LLM

### Query Generation
1. Embed user query using OpenAI
2. Search tables collection → get top K relevant tables
3. Search columns collection (filtered by tables) → get top K columns
4. Retrieve stored values for selected columns
5. Build context with tables, columns, and values
6. LLM generates MongoDB query with proper date handling
7. Execute query and return formatted results

### Date Handling
The system automatically converts date strings to Python datetime objects:
- ISO 8601: `"2025-12-01T00:00:00Z"`
- Space-separated: `"2025-12-01 00:00:00"`
- Date only: `"2025-12-01"`
- Wrapper formats: `datetime("...")`, `ISODate("...")`

## Troubleshooting

### "Cannot connect to API server"
- Ensure Flask backend is running on port 5000
- Check if MongoDB Atlas cluster is accessible (verify connection string)

### "Failed to infer schema"
- Verify your LLM API keys are valid
- Check your internet connection
- Try a different LLM provider

### "Date queries return empty results"
- Restart the backend to apply date conversion fixes
- Check the console logs for converted query format

### "No tables found"
- Create a new session and upload files
- Ensure the Excel file has data and headers
- Check MongoDB Atlas connection string and network access

## Technologies Used

- **Backend**: Flask, Python 3.9+
- **Frontend**: Streamlit
- **Database**: MongoDB Atlas
- **Vector Store**: ChromaDB
- **Embeddings**: OpenAI text-embedding-3-large
- **LLMs**: Google Gemini, OpenAI GPT-4, Anthropic Claude

## License

MIT License
