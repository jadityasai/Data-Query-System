"""
Main application entry point for the Multi-Table NL Data Query System.
Run this file to start the Flask backend server.
"""

from backend.routes import app
from backend.config import config

if __name__ == '__main__':
    print("=" * 60)
    print("Multi-Table Natural Language Data Query System")
    print("=" * 60)
    print(f"Starting Flask API server...")
    print(f"Host: {config.FLASK_HOST}")
    print(f"Port: {config.FLASK_PORT}")
    print(f"Debug: {config.FLASK_DEBUG}")
    print("=" * 60)
    print("API Endpoints:")
    print("  - Health Check: GET /api/health")
    print("  - Create Session: POST /api/session")
    print("  - Upload File: POST /api/upload")
    print("  - List Tables: GET /api/tables")
    print("  - Execute Query: POST /api/query")
    print("=" * 60)
    print("Available LLM Providers:", config.get_available_llm_providers())
    print("=" * 60)

    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG
    )
