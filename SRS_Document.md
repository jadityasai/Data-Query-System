# Software Requirements Specification (SRS)

## Natural Language Data Query System

**Version:** 2.0
**Date:** December 23, 2025
**Project Name:** CloudLeep Data Query System

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [System Architecture](#3-system-architecture)
4. [Specific Requirements](#4-specific-requirements)
5. [API Specifications](#5-api-specifications)
6. [Non-Functional Requirements](#6-non-functional-requirements)
7. [Appendices](#7-appendices)

---

## 1. Introduction

### 1.1 Purpose

This Software Requirements Specification (SRS) document provides a comprehensive description of the Multi-Table Natural Language Data Query System. It details the functional and non-functional requirements for a system that enables users to upload Excel files, store data in MongoDB, and query the data using natural language processed by Large Language Models (LLMs).

### 1.2 Scope

The Multi-Table Natural Language Data Query System is a web-based application that:

1. Allows users to upload multiple Excel files containing structured data
2. Automatically infers data types and generates descriptions using LLM analysis
3. Stores data in MongoDB Atlas with proper type conversion
4. Creates semantic embeddings for tables, columns, and values in ChromaDB (three collections)
5. Supports editable descriptions with automatic re-embedding
6. Accepts natural language queries from users
7. Uses two-level semantic search plus value retrieval to identify relevant context
8. Generates MongoDB queries using LLMs with automatic date conversion
9. Persists sessions in MongoDB for cross-restart availability
10. Returns query results in a user-friendly format

**In Scope:**
- Excel file upload and processing
- Dynamic schema inference with LLM-generated descriptions
- Editable table and column descriptions
- Multi-table data storage in MongoDB Atlas
- Three-level vector embeddings (tables, columns, values) in ChromaDB
- Natural language to MongoDB query conversion
- Automatic date string to datetime conversion
- Support for multiple LLM providers (Gemini, OpenAI, Claude)
- Persistent session management in MongoDB
- Admin controls for clearing all data
- Web-based user interface (Streamlit)
- RESTful API backend (Flask)

**Out of Scope:**
- User authentication and authorization
- Multi-user concurrent access
- Real-time data synchronization
- Mobile application interface
- Data visualization and charting

### 1.3 Definitions, Acronyms, and Abbreviations

| Term | Definition |
|------|------------|
| API | Application Programming Interface |
| ChromaDB | Open-source vector database for AI applications |
| LLM | Large Language Model |
| MongoDB Atlas | Cloud-hosted NoSQL document-oriented database service |
| NL | Natural Language |
| REST | Representational State Transfer |
| UUID | Universally Unique Identifier |
| Vector Embedding | Numerical representation of text for semantic similarity |
| Re-embedding | Process of regenerating vector embeddings after content changes |

### 1.4 References

| Document | Description |
|----------|-------------|
| OpenAI API Documentation | API reference for GPT models and embeddings |
| Google Gemini API Documentation | API reference for Gemini models |
| Anthropic Claude API Documentation | API reference for Claude models |
| MongoDB Documentation | Official MongoDB documentation |
| ChromaDB Documentation | Official ChromaDB documentation |
| Flask Documentation | Official Flask web framework documentation |
| Streamlit Documentation | Official Streamlit documentation |

---

## 2. Overall Description

### 2.1 Product Perspective

The Multi-Table Natural Language Data Query System is a standalone web application designed to bridge the gap between non-technical users and database querying. It leverages modern AI technologies to enable natural language interactions with structured data.

#### 2.1.1 System Context Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                           External Systems                           │
├─────────────────┬─────────────────┬─────────────────────────────────┤
│   OpenAI API    │   Gemini API    │        Claude API               │
│  (GPT + Embed)  │   (Default)     │                                 │
└────────┬────────┴────────┬────────┴──────────────┬──────────────────┘
         │                 │                       │
         └─────────────────┼───────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│              Multi-Table NL Data Query System                        │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────────────┐   │
│  │   Streamlit   │  │   Flask API   │  │   Data Storage        │   │
│  │   Frontend    │◄─►   Backend     │◄─► MongoDB Atlas+ChromaDB│   │
│  │ (Single Page) │  │               │  │  (3 Collections/Sess) │   │
│  └───────────────┘  └───────────────┘  └───────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                           ▲
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                              User                                    │
│            (Uploads Excel files, edits descriptions,                 │
│             asks natural language queries)                           │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Product Functions

#### PF-1: Excel File Upload and Processing
- Upload Excel files through web interface
- Support multiple file uploads per session
- Assign custom or auto-generated table names
- 10-step processing pipeline

#### PF-2: LLM-Based Schema Inference
- Extract column names and sample values from Excel
- Send to LLM for data type inference
- Generate table description and column descriptions
- Support types: string, integer, float, datetime, boolean
- Detect formats: currency, date, percentage

#### PF-3: Editable Descriptions
- Edit table descriptions via UI
- Edit individual column descriptions
- Automatic re-embedding in ChromaDB on changes
- Persist changes to MongoDB session

#### PF-4: Data Storage
- Store each Excel file as a separate MongoDB Atlas collection
- Apply inferred data types during insertion
- Create indexes on commonly queried fields
- Persistent sessions in `_sessions` collection

#### PF-5: Three-Level Vector Embedding
- Create table-level embeddings in `tables_{session_id}`
- Create column-level embeddings in `columns_{session_id}`
- Create value-level embeddings in `values_{session_id}`
- Support re-embedding when descriptions change

#### PF-6: Natural Language Query Processing
- Accept plain English queries from users
- Perform two-level semantic search (tables → columns)
- Retrieve possible values for selected columns
- Generate MongoDB queries using LLMs
- Automatic date string conversion before execution
- Execute queries and return results

#### PF-7: Session Management
- Persistent sessions stored in MongoDB
- Create, rename, delete sessions
- Switch between existing sessions
- Sessions survive server restarts

#### PF-8: Admin Controls
- Clear all data with one click
- Delete all sessions, MongoDB collections, ChromaDB embeddings
- Clean up uploaded files

### 2.3 Operating Environment

#### 2.3.1 Software Requirements

| Component | Requirement |
|-----------|-------------|
| Python | 3.9 or higher (tested with 3.13.9) |
| MongoDB Atlas | Cloud-hosted database (M0 free tier or higher) |
| Web Browser | Chrome 90+, Firefox 88+, Safari 14+, Edge 90+ |

#### 2.3.2 Dependencies

```
# Backend
flask>=3.0.0
flask-cors>=4.0.0
pymongo>=4.6.0
dnspython>=2.4.0
python-dotenv>=1.0.0
python-dateutil>=2.8.0

# Data Processing
pandas>=2.1.0
openpyxl>=3.1.0
numpy>=1.24.0

# Vector Database
chromadb>=0.4.22

# LLM Providers
openai>=1.12.0
google-genai>=1.0.0
anthropic>=0.18.0

# Frontend
streamlit>=1.31.0
requests>=2.31.0
```

---

## 3. System Architecture

### 3.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                            PRESENTATION LAYER                            │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                     Streamlit Frontend (Single Page)               │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐ │  │
│  │  │ Session     │  │   Table     │  │   Query     │  │  Results  │ │  │
│  │  │ Manager     │  │  Manager    │  │   Input     │  │  Display  │ │  │
│  │  │ (Sidebar)   │  │ + Edit Desc │  │             │  │           │ │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └───────────┘ │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼ HTTP/REST
┌─────────────────────────────────────────────────────────────────────────┐
│                            APPLICATION LAYER                             │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                        Flask API Backend                           │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐ │  │
│  │  │   Routes    │  │   Session   │  │    Table    │  │  Admin    │ │  │
│  │  │  (routes.py)│  │  Manager    │  │   Manager   │  │  Clear    │ │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └───────────┘ │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                             SERVICE LAYER                                │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────┐  │
│  │   Data Loader   │  │   LLM Service   │  │     Vector Store        │  │
│  │                 │  │                 │  │                         │  │
│  │ • read_excel()  │  │ • infer_schema()│  │ • embed_table()         │  │
│  │ • apply_schema()│  │ • generate_     │  │ • embed_columns()       │  │
│  │ • load_to_mongo │  │   query()       │  │ • embed_column_values() │  │
│  │ • extract_      │  │ • _build_       │  │ • update_table_embed()  │  │
│  │   unique_values │  │   values_context│  │ • update_column_embed() │  │
│  └─────────────────┘  └─────────────────┘  │ • get_values_for_cols() │  │
│                                            │ • two_level_search()    │  │
│  ┌─────────────────────────────────────────┴─────────────────────────┐  │
│  │                      Embedding Service                             │  │
│  │              (OpenAI text-embedding-3-large)                       │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              DATA LAYER                                  │
│  ┌─────────────────────────────┐  ┌─────────────────────────────────┐   │
│  │       MongoDB Atlas         │  │           ChromaDB              │   │
│  │       (Cloud DB)            │  │                                 │   │
│  │  Collections:               │  │  Collections (per session):    │   │
│  │  • _sessions (persistent)   │  │  • tables_{session_id}          │   │
│  │  • {session}_{table_name}   │  │  • columns_{session_id}         │   │
│  │                             │  │  • values_{session_id}          │   │
│  └─────────────────────────────┘  └─────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              Backend Components                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────────────┐   │
│  │   config.py  │      │  routes.py   │      │  session_manager.py  │   │
│  │              │      │              │      │                      │   │
│  │ • API Keys   │◄────►│ • /upload    │◄────►│ • create_session()   │   │
│  │ • DB URIs    │      │ • /tables    │      │ • get_session()      │   │
│  │ • Settings   │      │ • /query     │      │ • list_all_sessions()│   │
│  │              │      │ • /admin/    │      │ • rename_session()   │   │
│  │              │      │   clear-all  │      │ • _save_to_mongodb() │   │
│  └──────────────┘      └──────┬───────┘      └──────────┬───────────┘   │
│                               │                         │               │
│                               ▼                         ▼               │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────────────┐   │
│  │ data_loader  │      │table_manager │      │    llm_service.py    │   │
│  │    .py       │      │    .py       │      │                      │   │
│  │              │      │              │      │ • infer_schema()     │   │
│  │ • read_excel │◄────►│ • add_table  │◄────►│ • generate_query()   │   │
│  │ • apply_     │      │ • update_    │      │ • _build_values_     │   │
│  │   schema()   │      │   table_desc │      │   context()          │   │
│  │ • extract_   │      │ • update_    │      │ • call_gemini()      │   │
│  │   unique_    │      │   column_desc│      │ • call_openai()      │   │
│  │   values()   │      │              │      │ • call_claude()      │   │
│  └──────┬───────┘      └──────────────┘      └──────────┬───────────┘   │
│         │                                               │               │
│         ▼                                               ▼               │
│  ┌──────────────┐                              ┌──────────────────────┐  │
│  │ database.py  │                              │   vector_store.py    │  │
│  │ (Atlas conn) │                              │                      │  │
│  │ • connect()  │                              │ • embed_table()      │  │
│  │ • insert_    │                              │ • embed_columns()    │  │
│  │   documents()│                              │ • embed_column_      │  │
│  │ • execute_   │                              │   values()           │  │
│  │   query()    │                              │ • update_table_      │  │
│  │ • _convert_  │                              │   embedding()        │  │
│  │   dates_in_  │                              │ • update_column_     │  │
│  │   query()    │                              │   embedding()        │  │
│  └──────┬───────┘                              │ • get_values_for_    │  │
│         │                                      │   columns()          │  │
│         ▼                                      │ • two_level_search() │  │
│  ┌──────────────┐                              └──────────┬───────────┘  │
│  │MongoDB Atlas │                                         │              │
│  │  (Cloud)     │                              ┌──────────┴───────────┐  │
│  │ • _sessions  │                              │ embedding_service.py │  │
│  │ • {sess}_    │                              │                      │  │
│  │   {table}    │                              │ • get_embedding()    │  │
│  └──────────────┘                              │ • get_embeddings_    │  │
│                                                │   batch()            │  │
│                                                └──────────┬───────────┘  │
│                                                           │              │
│                                                           ▼              │
│                                                ┌──────────────────────┐  │
│                                                │      ChromaDB        │  │
│                                                │ • tables_{sess}      │  │
│                                                │ • columns_{sess}     │  │
│                                                │ • values_{sess}      │  │
│                                                └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.3 Data Flow

#### 3.3.1 Upload Pipeline (10 Steps)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                        Upload Processing Pipeline                         │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  Step 1: Read Excel File                                                  │
│    └─► Extract DataFrame and sample values (5 non-null per column)       │
│                                                                           │
│  Step 2: LLM Schema Inference                                             │
│    └─► Send columns + samples to LLM                                      │
│    └─► Receive: data types, formats, descriptions, table description     │
│                                                                           │
│  Step 3: Apply Schema to DataFrame                                        │
│    └─► Convert columns to inferred types (datetime, float, int, etc.)    │
│                                                                           │
│  Step 4: Convert to MongoDB Documents                                     │
│    └─► Handle pandas types (Timestamp, NA, numpy types)                  │
│                                                                           │
│  Step 5: Create Table Entry                                               │
│    └─► Generate table_id, table_name, mongo_collection name              │
│    └─► Store in session with schema and description                      │
│                                                                           │
│  Step 6: Create ChromaDB Collections                                      │
│    └─► tables_{session_id}, columns_{session_id}, values_{session_id}    │
│                                                                           │
│  Step 7: Load to MongoDB Atlas                                            │
│    └─► Insert documents, create indexes on date/cost fields              │
│                                                                           │
│  Step 8: Embed Table in ChromaDB                                          │
│    └─► Rich description with columns, types, semantic hints              │
│                                                                           │
│  Step 9: Embed Columns in ChromaDB                                        │
│    └─► Each column with type, format, description, samples               │
│                                                                           │
│  Step 10: Embed Column Values                                             │
│    └─► Extract up to 20 unique values per column                         │
│    └─► Store top 10 in values collection for LLM context                 │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

#### 3.3.2 Query Flow

```
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│  User    │  │Streamlit │  │  Flask   │  │ ChromaDB │  │   LLM    │  │ MongoDB  │
│          │  │    UI    │  │   API    │  │          │  │ Service  │  │          │
└────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘
     │             │             │             │             │             │
     │ 1. Enter    │             │             │             │             │
     │    query    │             │             │             │             │
     │────────────►│             │             │             │             │
     │             │ 2. POST     │             │             │             │
     │             │    /query   │             │             │             │
     │             │────────────►│             │             │             │
     │             │             │ 3. Search   │             │             │
     │             │             │    tables   │             │             │
     │             │             │────────────►│             │             │
     │             │             │◄────────────│             │             │
     │             │             │ 4. Top K    │             │             │
     │             │             │    tables   │             │             │
     │             │             │             │             │             │
     │             │             │ 5. Search   │             │             │
     │             │             │    columns  │             │             │
     │             │             │────────────►│             │             │
     │             │             │◄────────────│             │             │
     │             │             │ 6. Top K    │             │             │
     │             │             │    columns  │             │             │
     │             │             │             │             │             │
     │             │             │ 7. Get values│            │             │
     │             │             │    for cols │             │             │
     │             │             │────────────►│             │             │
     │             │             │◄────────────│             │             │
     │             │             │ 8. Column   │             │             │
     │             │             │    values   │             │             │
     │             │             │             │             │             │
     │             │             │ 9. Build context          │             │
     │             │             │    (tables+cols+values)   │             │
     │             │             │────────────────────────►│             │
     │             │             │◄────────────────────────│             │
     │             │             │ 10. MongoDB │             │             │
     │             │             │     query   │             │             │
     │             │             │             │             │             │
     │             │             │ 11. Convert dates         │             │
     │             │             │     & execute             │             │
     │             │             │────────────────────────────────────────►│
     │             │             │◄────────────────────────────────────────│
     │             │             │ 12. Results │             │             │
     │             │◄────────────│             │             │             │
     │◄────────────│ 13. Display │             │             │             │
     │    results  │             │             │             │             │
```

---

## 4. Specific Requirements

### 4.1 Functional Requirements

#### 4.1.1 Session Management (SM)

| ID | Requirement | Priority |
|----|-------------|----------|
| SM-01 | System shall generate a unique session ID (UUID) for each new session | High |
| SM-02 | System shall persist sessions in MongoDB Atlas `_sessions` collection | High |
| SM-03 | Sessions shall survive server restarts | High |
| SM-04 | System shall allow listing all existing sessions | High |
| SM-05 | System shall allow renaming sessions | Medium |
| SM-06 | System shall allow switching between sessions | High |
| SM-07 | Session data shall include: id, name, created_at, updated_at, tables list | High |

#### 4.1.2 File Upload (FU)

| ID | Requirement | Priority |
|----|-------------|----------|
| FU-01 | System shall accept Excel files in .xlsx format | High |
| FU-02 | System shall support uploading multiple Excel files per session | High |
| FU-03 | System shall allow users to specify a custom table name | Medium |
| FU-04 | System shall auto-generate table name from filename if not provided | Medium |
| FU-05 | System shall execute 10-step processing pipeline | High |
| FU-06 | System shall store uploaded files in uploads/{session_id}/ directory | High |

#### 4.1.3 Schema Inference (SI)

| ID | Requirement | Priority |
|----|-------------|----------|
| SI-01 | System shall extract 5 sample values for each column | High |
| SI-02 | System shall send column names and samples to LLM | High |
| SI-03 | LLM shall return data types, formats, and descriptions | High |
| SI-04 | LLM shall generate table-level description | High |
| SI-05 | System shall support types: string, integer, float, datetime, boolean | High |
| SI-06 | System shall detect formats: currency, date, percentage | Medium |

#### 4.1.4 Description Management (DM)

| ID | Requirement | Priority |
|----|-------------|----------|
| DM-01 | System shall display table description in UI | High |
| DM-02 | System shall display column descriptions in UI | High |
| DM-03 | System shall allow editing table descriptions | High |
| DM-04 | System shall allow editing column descriptions | High |
| DM-05 | System shall re-embed table in ChromaDB when description changes | High |
| DM-06 | System shall re-embed column in ChromaDB when description changes | High |
| DM-07 | Description changes shall persist to MongoDB Atlas session | High |

#### 4.1.5 Vector Embedding (VE)

| ID | Requirement | Priority |
|----|-------------|----------|
| VE-01 | System shall create three ChromaDB collections per session | High |
| VE-02 | Tables collection shall store table-level embeddings | High |
| VE-03 | Columns collection shall store column-level embeddings with semantic hints | High |
| VE-04 | Values collection shall store unique values per column (up to 10) | High |
| VE-05 | System shall use OpenAI text-embedding-3-large | High |
| VE-06 | System shall support re-embedding on description updates | High |
| VE-07 | System shall add semantic hints based on column name patterns | Medium |

#### 4.1.6 Natural Language Query (NQ)

| ID | Requirement | Priority |
|----|-------------|----------|
| NQ-01 | System shall accept natural language queries in plain English | High |
| NQ-02 | System shall perform two-level semantic search (tables → columns) | High |
| NQ-03 | System shall retrieve top K tables (default 5) | High |
| NQ-04 | System shall retrieve top K columns (default 10) from selected tables | High |
| NQ-05 | System shall retrieve possible values for selected columns | High |
| NQ-06 | System shall build context with tables, columns, and values | High |
| NQ-07 | LLM shall generate valid MongoDB query using context | High |
| NQ-08 | System shall convert date strings to datetime objects before execution | High |
| NQ-09 | System shall execute generated query and return results | High |

#### 4.1.7 Date Handling (DH)

| ID | Requirement | Priority |
|----|-------------|----------|
| DH-01 | System shall convert ISO 8601 date strings to datetime | High |
| DH-02 | System shall convert space-separated datetime strings | High |
| DH-03 | System shall convert date-only strings | High |
| DH-04 | System shall handle datetime("...") wrapper format | High |
| DH-05 | System shall handle ISODate("...") wrapper format | High |
| DH-06 | Date conversion shall be recursive for nested queries | High |

#### 4.1.8 Admin Controls (AC)

| ID | Requirement | Priority |
|----|-------------|----------|
| AC-01 | System shall provide clear-all-data endpoint | High |
| AC-02 | Clear-all shall delete all sessions from MongoDB Atlas | High |
| AC-03 | Clear-all shall delete all data collections from MongoDB Atlas | High |
| AC-04 | Clear-all shall delete all ChromaDB collections | High |
| AC-05 | Clear-all shall delete all uploaded files | High |
| AC-06 | UI shall require confirmation before clear-all | High |

### 4.2 Database Requirements

#### 4.2.1 MongoDB Atlas Schema

**Sessions Collection:** `_sessions`

```json
{
  "id": "sess_abc12345",
  "name": "My Analysis Session",
  "created_at": "2025-12-23T10:00:00",
  "updated_at": "2025-12-23T10:30:00",
  "active_table": "tbl_a1b2c3d4",
  "tables": [
    {
      "table_id": "tbl_a1b2c3d4",
      "table_name": "shipments",
      "table_description": "Shipment records with costs and dates",
      "original_filename": "shipment_data.xlsx",
      "mongo_collection": "sess_abc12345_shipments",
      "schema": {
        "Ref #": {"type": "string", "description": "..."},
        "Ship Date": {"type": "datetime", "format": "date", "description": "..."},
        "Discounted Cost": {"type": "float", "format": "currency", "description": "..."}
      },
      "record_count": 4965,
      "column_count": 36,
      "uploaded_at": "2025-12-23T10:05:00"
    }
  ]
}
```

#### 4.2.2 ChromaDB Schema

**Collection 1: `tables_{session_id}`**

| Field | Type | Description |
|-------|------|-------------|
| id | string | {session_id}_{table_name} |
| document | string | Rich table description with columns and hints |
| embedding | float[] | 3072-dimensional vector |
| metadata.table_id | string | Table identifier |
| metadata.table_name | string | Table name |
| metadata.mongo_collection | string | MongoDB collection name |
| metadata.record_count | integer | Number of records |

**Collection 2: `columns_{session_id}`**

| Field | Type | Description |
|-------|------|-------------|
| id | string | {session_id}_{table_name}_{column_name} |
| document | string | Column description with semantic hints |
| embedding | float[] | 3072-dimensional vector |
| metadata.table_name | string | Table name |
| metadata.column_name | string | Column name |
| metadata.full_column_name | string | table.column format |
| metadata.data_type | string | Inferred data type |
| metadata.description | string | LLM-generated description |

**Collection 3: `values_{session_id}`**

| Field | Type | Description |
|-------|------|-------------|
| id | string | {session_id}_{table_name}_{column_name}_values |
| document | string | Column with possible values |
| embedding | float[] | 3072-dimensional vector |
| metadata.full_column_name | string | table.column format |
| metadata.values | string | Comma-separated unique values |
| metadata.value_count | integer | Number of unique values stored |

---

## 5. API Specifications

### 5.1 Session Endpoints

#### GET `/api/sessions`
List all sessions.

**Response:**
```json
{
  "success": true,
  "sessions": [
    {"id": "sess_abc", "name": "Analysis 1", "tables_count": 2, "total_records": 5000}
  ],
  "count": 1
}
```

#### POST `/api/session`
Create new session.

#### GET `/api/session?session_id=xxx`
Get session info.

#### DELETE `/api/session?session_id=xxx`
Delete session and all data.

#### PUT `/api/session/rename`
Rename session.

### 5.2 Table Endpoints

#### POST `/api/upload`
Upload Excel file (multipart/form-data).

#### GET `/api/tables?session_id=xxx`
List tables with descriptions.

#### GET `/api/tables/{table_id}?session_id=xxx`
Get table details.

#### DELETE `/api/tables/{table_id}?session_id=xxx`
Delete table.

#### GET `/api/schema/{table_id}?session_id=xxx`
Get table schema.

### 5.3 Description Update Endpoints

#### PUT `/api/tables/{table_id}/description`
Update table description and re-embed.

**Request:**
```json
{
  "session_id": "sess_abc",
  "description": "Updated table description"
}
```

**Response:**
```json
{
  "success": true,
  "table_id": "tbl_xyz",
  "description": "Updated table description",
  "re_embedded": true
}
```

#### PUT `/api/tables/{table_id}/column/{column_name}/description`
Update column description and re-embed.

### 5.4 Query Endpoint

#### POST `/api/query`
Execute natural language query.

**Request:**
```json
{
  "session_id": "sess_abc",
  "query": "How many shipments this month?",
  "llm_provider": "gemini"
}
```

**Response:**
```json
{
  "success": true,
  "retrieval": {
    "tables_searched": 1,
    "columns_searched": 5,
    "relevant_tables": [...],
    "relevant_columns": [...]
  },
  "generated_query": {
    "table": "shipments",
    "type": "aggregate",
    "query": [...],
    "explanation": "..."
  },
  "results": [...],
  "result_count": 1
}
```

### 5.5 Admin Endpoint

#### DELETE `/api/admin/clear-all`
Clear all data.

**Response:**
```json
{
  "success": true,
  "details": {
    "sessions_deleted": 3,
    "mongo_collections_deleted": 5,
    "chroma_collections_deleted": 9,
    "files_deleted": 5
  }
}
```

---

## 6. Non-Functional Requirements

### 6.1 Performance Requirements

| ID | Requirement | Target |
|----|-------------|--------|
| PR-01 | File upload processing time | < 30 seconds for 10,000 rows |
| PR-02 | Schema inference response time | < 10 seconds |
| PR-03 | Query response time | < 15 seconds |
| PR-04 | Re-embedding time | < 5 seconds per item |
| PR-05 | Date conversion overhead | < 100ms |

### 6.2 Reliability Requirements

| ID | Requirement |
|----|-------------|
| RR-01 | System shall handle LLM API failures gracefully |
| RR-02 | System shall handle database connection failures |
| RR-03 | Sessions shall persist across server restarts |
| RR-04 | System shall handle malformed date strings without crashing |

### 6.3 Maintainability Requirements

| ID | Requirement |
|----|-------------|
| MR-01 | All modules shall use singleton pattern for services |
| MR-02 | Configuration shall be externalized in .env files |
| MR-03 | Print statements shall include module prefix for debugging |

---

## 7. Appendices

### 7.1 Sample Queries

| Query | Expected Operation |
|-------|-------------------|
| "How many shipments this month?" | aggregate with $match on date, $count |
| "Total cost for December" | aggregate with $sum on cost field |
| "Top 5 expensive shipments" | find with sort and limit |
| "Shipments by status" | aggregate with $group by status |
| "Last 7 days shipments" | find with date range filter |

### 7.2 Environment Variables

```env
# Required
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=...
MONGODB_URI=mongodb+srv://...
MONGODB_DATABASE=shipment_query_db

# Optional
ANTHROPIC_API_KEY=sk-ant-...
TOP_K_TABLES=5
TOP_K_COLUMNS=10
FLASK_DEBUG=true
```

### 7.3 Date Format Examples

| Input Format | Converted To |
|--------------|--------------|
| `"2025-12-01T00:00:00Z"` | datetime(2025, 12, 1, 0, 0, 0) |
| `"2025-12-01 14:30:00"` | datetime(2025, 12, 1, 14, 30, 0) |
| `"2025-12-01"` | datetime(2025, 12, 1, 0, 0, 0) |
| `datetime("2025-12-01T00:00:00Z")` | datetime(2025, 12, 1, 0, 0, 0) |
| `ISODate("2025-12-01T00:00:00Z")` | datetime(2025, 12, 1, 0, 0, 0) |

---

## Document History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-12-23 | Initial version |
| 2.0 | 2025-12-23 | Added: three-level search (values), persistent sessions, editable descriptions, date handling, admin controls |

---

**End of Document**
