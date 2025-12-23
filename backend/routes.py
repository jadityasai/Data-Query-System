"""
Flask API Routes for the Multi-Table NL Data Query System.
Defines all REST API endpoints.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from werkzeug.utils import secure_filename

from .config import config
from .session_manager import session_manager
from .table_manager import table_manager
from .data_loader import data_loader
from .llm_service import llm_service
from .database import db
from .vector_store import vector_store


def create_app():
    """Create and configure Flask application."""
    app = Flask(__name__)
    CORS(app)

    # Configure upload settings
    app.config['MAX_CONTENT_LENGTH'] = config.MAX_CONTENT_LENGTH
    app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER

    # Ensure upload folder exists
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)

    # ==================== HEALTH CHECK ====================

    @app.route('/api/health', methods=['GET'])
    def health_check():
        """Health check endpoint."""
        print("\n[API] GET /api/health - Health check requested")
        # Check MongoDB connection
        mongo_status = "disconnected"
        try:
            db.connect()
            mongo_status = "connected"
        except Exception:
            mongo_status = "disconnected"

        print(f"[API] Health check: MongoDB={mongo_status}")
        return jsonify({
            "status": "healthy",
            "service": "Multi-Table NL Data Query System",
            "mongodb": mongo_status
        })

    # ==================== ADMIN ENDPOINTS ====================

    @app.route('/api/admin/clear-all', methods=['DELETE'])
    def clear_all_data():
        """Clear all data: sessions, MongoDB collections, ChromaDB collections, and uploaded files."""
        print("\n" + "="*60)
        print("[API] DELETE /api/admin/clear-all - CLEARING ALL DATA")
        print("="*60)

        results = {
            "sessions_deleted": 0,
            "mongo_collections_deleted": 0,
            "chroma_collections_deleted": 0,
            "files_deleted": 0,
            "errors": []
        }

        try:
            # Step 1: Get all sessions
            all_sessions = session_manager.list_all_sessions()
            print(f"[API] Found {len(all_sessions)} sessions to delete")

            # Step 2: Delete each session's data
            for sess in all_sessions:
                session_id = sess["id"]
                try:
                    # Delete ChromaDB collections for this session
                    vector_store.delete_collections(session_id)
                    results["chroma_collections_deleted"] += 3  # tables, columns, values

                    # Get tables and delete MongoDB collections
                    tables = session_manager.get_tables(session_id)
                    for table in tables:
                        mongo_collection = table.get("mongo_collection")
                        if mongo_collection:
                            db.drop_collection(mongo_collection)
                            results["mongo_collections_deleted"] += 1

                    # Delete session
                    session_manager.delete_session(session_id)
                    results["sessions_deleted"] += 1
                    print(f"[API] Deleted session: {session_id}")

                except Exception as e:
                    results["errors"].append(f"Error deleting session {session_id}: {str(e)}")
                    print(f"[API] Error deleting session {session_id}: {e}")

            # Step 3: Delete sessions collection from MongoDB
            try:
                db.drop_collection("_sessions")
                print("[API] Deleted _sessions collection")
            except Exception as e:
                results["errors"].append(f"Error deleting _sessions: {str(e)}")

            # Step 4: Clean up upload folder
            import shutil
            if os.path.exists(config.UPLOAD_FOLDER):
                for item in os.listdir(config.UPLOAD_FOLDER):
                    item_path = os.path.join(config.UPLOAD_FOLDER, item)
                    try:
                        if os.path.isdir(item_path):
                            shutil.rmtree(item_path)
                        else:
                            os.remove(item_path)
                        results["files_deleted"] += 1
                    except Exception as e:
                        results["errors"].append(f"Error deleting {item_path}: {str(e)}")
                print(f"[API] Deleted {results['files_deleted']} items from upload folder")

            # Step 5: Clear ChromaDB persist directory
            chroma_dir = config.CHROMA_PERSIST_DIR
            if os.path.exists(chroma_dir):
                try:
                    shutil.rmtree(chroma_dir)
                    os.makedirs(chroma_dir, exist_ok=True)
                    print("[API] Cleared ChromaDB persist directory")
                except Exception as e:
                    results["errors"].append(f"Error clearing ChromaDB dir: {str(e)}")

            print(f"[API] Clear all complete: {results}")
            print("="*60 + "\n")

            return jsonify({
                "success": True,
                "message": "All data cleared successfully",
                "details": results
            })

        except Exception as e:
            print(f"[API] ERROR clearing all data: {e}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "error": str(e),
                "details": results
            }), 500

    # ==================== SESSION ENDPOINTS ====================

    @app.route('/api/sessions', methods=['GET'])
    def list_all_sessions():
        """List all available sessions."""
        print("\n[API] GET /api/sessions - Listing all sessions")
        sessions = session_manager.list_all_sessions()
        print(f"[API] Found {len(sessions)} sessions")
        return jsonify({
            "success": True,
            "sessions": sessions,
            "count": len(sessions)
        })

    @app.route('/api/session', methods=['POST'])
    def create_session():
        """Create a new session."""
        print("\n[API] POST /api/session - Creating new session")

        # Get optional session name from request
        session_name = None
        if request.is_json and request.json:
            session_name = request.json.get('name')

        session = session_manager.create_session(name=session_name)
        print(f"[API] Session created: {session['id']} ({session['name']})")

        # Create ChromaDB collections for the session
        vector_store.create_collections(session["id"])

        # Create upload directory for session
        session_upload_dir = os.path.join(config.UPLOAD_FOLDER, session["id"])
        os.makedirs(session_upload_dir, exist_ok=True)
        print(f"[API] Upload directory created: {session_upload_dir}")

        return jsonify({
            "success": True,
            "session": session
        })

    @app.route('/api/session', methods=['GET'])
    def get_session():
        """Get session information."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        session = session_manager.get_session(session_id)

        if not session:
            return jsonify({
                "success": False,
                "error": "Session not found"
            }), 404

        stats = session_manager.get_session_stats(session_id)

        return jsonify({
            "success": True,
            "session": stats
        })

    @app.route('/api/session', methods=['DELETE'])
    def delete_session():
        """Delete a session and all its data."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        print(f"\n[API] DELETE /api/session - Deleting session: {session_id}")
        result = data_loader.clear_session_data(session_id)

        return jsonify(result)

    @app.route('/api/session/rename', methods=['PUT'])
    def rename_session():
        """Rename a session."""
        data = request.json
        session_id = data.get('session_id')
        new_name = data.get('name')

        if not session_id or not new_name:
            return jsonify({
                "success": False,
                "error": "session_id and name are required"
            }), 400

        print(f"\n[API] PUT /api/session/rename - Renaming session {session_id} to '{new_name}'")
        success = session_manager.rename_session(session_id, new_name)

        if success:
            return jsonify({
                "success": True,
                "session_id": session_id,
                "name": new_name
            })
        else:
            return jsonify({
                "success": False,
                "error": "Session not found"
            }), 404

    # ==================== UPLOAD ENDPOINT ====================

    @app.route('/api/upload', methods=['POST'])
    def upload_file():
        """Upload Excel file and create new table."""
        print("\n" + "="*60)
        print("[API] POST /api/upload - File upload started")
        print("="*60)
        # Check if file is present
        if 'file' not in request.files:
            return jsonify({
                "success": False,
                "error": "No file provided"
            }), 400

        file = request.files['file']

        if file.filename == '':
            return jsonify({
                "success": False,
                "error": "No file selected"
            }), 400

        # Validate file extension
        if not file.filename.endswith('.xlsx'):
            return jsonify({
                "success": False,
                "error": "Invalid file format. Please upload an Excel (.xlsx) file."
            }), 400

        # Get or create session
        session_id = request.form.get('session_id')
        if not session_id:
            session = session_manager.create_session()
            session_id = session["id"]
            vector_store.create_collections(session_id)

        # Verify session exists
        if not session_manager.get_session(session_id):
            return jsonify({
                "success": False,
                "error": "Session not found"
            }), 404

        # Check MongoDB connection
        try:
            db.connect()
        except Exception as e:
            return jsonify({
                "success": False,
                "error": f"MongoDB connection failed: {str(e)}. Please ensure MongoDB is running."
            }), 503

        # Get optional parameters
        table_name = request.form.get('table_name', '')
        llm_provider = request.form.get('llm_provider', 'gemini')

        print(f"[API] Upload details:")
        print(f"  - Session ID: {session_id}")
        print(f"  - Filename: {file.filename}")
        print(f"  - Custom table name: {table_name or 'None'}")
        print(f"  - LLM Provider: {llm_provider}")

        # Create session upload directory
        session_upload_dir = os.path.join(config.UPLOAD_FOLDER, session_id)
        os.makedirs(session_upload_dir, exist_ok=True)

        # Save file
        filename = secure_filename(file.filename)
        file_path = os.path.join(session_upload_dir, filename)
        file.save(file_path)
        print(f"[API] File saved to: {file_path}")

        print(f"[API] Starting data processing...")
        # Process the upload
        result = data_loader.process_upload(
            session_id=session_id,
            file_path=file_path,
            filename=filename,
            custom_table_name=table_name if table_name else None,
            llm_provider=llm_provider
        )

        if result["success"]:
            print(f"[API] Upload SUCCESS: {result.get('message', 'Completed')}")
            print("="*60 + "\n")
            return jsonify(result)
        else:
            print(f"[API] Upload FAILED: {result.get('error', 'Unknown error')}")
            print("="*60 + "\n")
            return jsonify(result), 500

    # ==================== TABLE ENDPOINTS ====================

    @app.route('/api/tables', methods=['GET'])
    def list_tables():
        """List all tables in a session."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        tables = table_manager.list_tables(session_id)
        summary = table_manager.get_tables_summary(session_id)

        return jsonify({
            "success": True,
            "session_id": session_id,
            "tables": summary["tables"],
            "total_tables": summary["total_tables"],
            "total_records": summary["total_records"],
            "total_columns": summary["total_columns"]
        })

    @app.route('/api/tables/<table_id>', methods=['GET'])
    def get_table(table_id):
        """Get details of a specific table."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        table = table_manager.get_table(session_id, table_id)

        if not table:
            return jsonify({
                "success": False,
                "error": "Table not found"
            }), 404

        return jsonify({
            "success": True,
            "table": table
        })

    @app.route('/api/tables/<table_id>', methods=['DELETE'])
    def delete_table(table_id):
        """Delete a specific table."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        result = data_loader.delete_table_data(session_id, table_id)

        if result["success"]:
            remaining = len(table_manager.list_tables(session_id))
            active_table = table_manager.get_active_table(session_id)

            return jsonify({
                "success": True,
                "deleted_table": result["deleted_table"],
                "remaining_tables": remaining,
                "new_active_table": active_table["table_id"] if active_table else None
            })
        else:
            return jsonify(result), 500

    @app.route('/api/tables/<table_id>/rename', methods=['PUT'])
    def rename_table(table_id):
        """Rename a table."""
        session_id = request.json.get('session_id')
        new_name = request.json.get('new_name')

        if not session_id or not new_name:
            return jsonify({
                "success": False,
                "error": "session_id and new_name are required"
            }), 400

        # Get old name
        table = table_manager.get_table(session_id, table_id)
        if not table:
            return jsonify({
                "success": False,
                "error": "Table not found"
            }), 404

        old_name = table["table_name"]

        success = table_manager.rename_table(session_id, table_id, new_name)

        if success:
            return jsonify({
                "success": True,
                "table_id": table_id,
                "old_name": old_name,
                "new_name": new_name
            })
        else:
            return jsonify({
                "success": False,
                "error": "Failed to rename table. Name might already exist."
            }), 400

    @app.route('/api/tables/active', methods=['GET'])
    def get_active_table():
        """Get the currently active table."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        table = table_manager.get_active_table(session_id)

        return jsonify({
            "success": True,
            "active_table": table
        })

    @app.route('/api/tables/active', methods=['PUT'])
    def set_active_table():
        """Set the active table."""
        session_id = request.json.get('session_id')
        table_id = request.json.get('table_id')

        if not session_id or not table_id:
            return jsonify({
                "success": False,
                "error": "session_id and table_id are required"
            }), 400

        success = table_manager.set_active_table(session_id, table_id)

        if success:
            table = table_manager.get_table(session_id, table_id)
            return jsonify({
                "success": True,
                "active_table": {
                    "table_id": table_id,
                    "table_name": table["table_name"] if table else None
                }
            })
        else:
            return jsonify({
                "success": False,
                "error": "Failed to set active table"
            }), 400

    # ==================== SCHEMA ENDPOINT ====================

    @app.route('/api/schema/<table_id>', methods=['GET'])
    def get_schema(table_id):
        """Get schema of a specific table."""
        session_id = request.args.get('session_id')

        if not session_id:
            return jsonify({
                "success": False,
                "error": "session_id is required"
            }), 400

        table = table_manager.get_table(session_id, table_id)

        if not table:
            return jsonify({
                "success": False,
                "error": "Table not found"
            }), 404

        return jsonify({
            "success": True,
            "table_id": table_id,
            "table_name": table["table_name"],
            "schema": table["schema"],
            "column_count": table["column_count"]
        })

    # ==================== DESCRIPTION UPDATE ENDPOINTS ====================

    @app.route('/api/tables/<table_id>/description', methods=['PUT'])
    def update_table_description(table_id):
        """Update table description and re-embed in ChromaDB."""
        print(f"\n[API] PUT /api/tables/{table_id}/description - Updating table description")
        data = request.json
        session_id = data.get('session_id')
        description = data.get('description')

        if not session_id or not description:
            return jsonify({
                "success": False,
                "error": "session_id and description are required"
            }), 400

        # Get table
        table = table_manager.get_table(session_id, table_id)
        if not table:
            return jsonify({
                "success": False,
                "error": "Table not found"
            }), 404

        # Update description in session
        success = table_manager.update_table_description(session_id, table_id, description)
        if not success:
            return jsonify({
                "success": False,
                "error": "Failed to update table description"
            }), 500

        # Get updated table for re-embedding
        updated_table = table_manager.get_table(session_id, table_id)

        # Re-embed table in ChromaDB
        print(f"[API] Re-embedding table in ChromaDB...")
        embed_success = vector_store.update_table_embedding(
            session_id=session_id,
            table_info=updated_table,
            schema=updated_table.get("schema", {})
        )

        print(f"[API] Table description updated: {description[:50]}...")
        return jsonify({
            "success": True,
            "table_id": table_id,
            "description": description,
            "re_embedded": embed_success
        })

    @app.route('/api/tables/<table_id>/column/<column_name>/description', methods=['PUT'])
    def update_column_description(table_id, column_name):
        """Update column description and re-embed in ChromaDB."""
        print(f"\n[API] PUT /api/tables/{table_id}/column/{column_name}/description - Updating column description")
        data = request.json
        session_id = data.get('session_id')
        description = data.get('description')

        if not session_id or description is None:
            return jsonify({
                "success": False,
                "error": "session_id and description are required"
            }), 400

        # Get table
        table = table_manager.get_table(session_id, table_id)
        if not table:
            return jsonify({
                "success": False,
                "error": "Table not found"
            }), 404

        # Check column exists
        schema = table.get("schema", {})
        if column_name not in schema:
            return jsonify({
                "success": False,
                "error": f"Column '{column_name}' not found in table"
            }), 404

        # Update column description
        success = table_manager.update_column_description(session_id, table_id, column_name, description)
        if not success:
            return jsonify({
                "success": False,
                "error": "Failed to update column description"
            }), 500

        # Get updated table for re-embedding
        updated_table = table_manager.get_table(session_id, table_id)
        updated_col_info = updated_table.get("schema", {}).get(column_name, {})

        # Re-embed column in ChromaDB
        print(f"[API] Re-embedding column in ChromaDB...")
        embed_success = vector_store.update_column_embedding(
            session_id=session_id,
            table_info=updated_table,
            column_name=column_name,
            col_info=updated_col_info
        )

        print(f"[API] Column description updated: {column_name} = {description[:50]}...")
        return jsonify({
            "success": True,
            "table_id": table_id,
            "column_name": column_name,
            "description": description,
            "re_embedded": embed_success
        })

    # ==================== QUERY ENDPOINT ====================

    @app.route('/api/query', methods=['POST'])
    def execute_query():
        """Execute a natural language query."""
        print("\n" + "="*60)
        print("[API] POST /api/query - Query execution started")
        print("="*60)
        data = request.json

        session_id = data.get('session_id')
        query = data.get('query')
        llm_provider = data.get('llm_provider', 'gemini')
        table_id = data.get('table_id')  # Optional: specific table

        print(f"[API] Query details:")
        print(f"  - Session ID: {session_id}")
        print(f"  - User Query: {query}")
        print(f"  - LLM Provider: {llm_provider}")

        if not session_id or not query:
            return jsonify({
                "success": False,
                "error": "session_id and query are required"
            }), 400

        # Generate MongoDB query using LLM
        result = llm_service.generate_query(
            session_id=session_id,
            user_query=query,
            llm_provider=llm_provider
        )

        if not result["success"]:
            print(f"[API] Query generation FAILED: {result.get('error', 'Unknown error')}")
            return jsonify(result), 400

        print(f"[API] Query generated successfully")
        # Execute the generated query
        generated_query = result["generated_query"]
        print(f"[API] Generated MongoDB query: {generated_query}")

        if not generated_query or "mongo_collection" not in generated_query:
            return jsonify({
                "success": False,
                "error": "Failed to generate valid query"
            }), 400

        try:
            # Execute query on MongoDB
            collection_name = generated_query["mongo_collection"]
            query_type = generated_query.get("type", "find")
            mongo_query = generated_query.get("query", {})
            projection = generated_query.get("projection")

            print(f"[API] Executing MongoDB query on collection: {collection_name}")
            results = db.execute_query(
                collection_name=collection_name,
                query_type=query_type,
                query=mongo_query,
                projection=projection
            )

            print(f"[API] Query SUCCESS: {len(results)} results returned")
            print("="*60 + "\n")
            return jsonify({
                "success": True,
                "natural_query": query,
                "retrieval": {
                    "tables_searched": result["tables_searched"],
                    "columns_searched": result["columns_searched"],
                    "relevant_tables": result["relevant_tables"],
                    "relevant_columns": result["relevant_columns"]
                },
                "generated_query": generated_query,
                "results": results,
                "result_count": len(results)
            })

        except Exception as e:
            print(f"[API] Query execution FAILED: {str(e)}")
            print("="*60 + "\n")
            return jsonify({
                "success": False,
                "error": f"Query execution failed: {str(e)}",
                "generated_query": generated_query
            }), 500

    # ==================== DEBUG ENDPOINTS ====================

    @app.route('/api/relevant-columns', methods=['POST'])
    def get_relevant_columns():
        """Get relevant columns for a query (debug endpoint)."""
        data = request.json

        session_id = data.get('session_id')
        query = data.get('query')

        if not session_id or not query:
            return jsonify({
                "success": False,
                "error": "session_id and query are required"
            }), 400

        result = vector_store.two_level_search(session_id, query)

        return jsonify({
            "success": True,
            "query": query,
            "tables": result["tables"],
            "columns": result["columns"],
            "tables_count": result["tables_searched"],
            "columns_count": result["columns_searched"]
        })

    @app.route('/api/providers', methods=['GET'])
    def get_providers():
        """Get available LLM providers."""
        providers = llm_service.get_available_providers()

        return jsonify({
            "success": True,
            "providers": providers
        })

    return app


# Create app instance
app = create_app()


if __name__ == '__main__':
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG
    )
