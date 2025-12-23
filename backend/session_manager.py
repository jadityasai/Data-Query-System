"""
Session Manager module for handling user sessions.
Manages session creation, retrieval, and cleanup.
Sessions are persisted in MongoDB for durability.
"""

import uuid
from datetime import datetime
from typing import Dict, Optional, List
from threading import Lock


# Collection name for sessions
SESSIONS_COLLECTION = "_sessions"


class SessionManager:
    """Manages user sessions with MongoDB persistence."""

    _instance = None
    _lock = Lock()
    _db = None
    _initialized = False

    def __new__(cls):
        """Singleton pattern for session manager."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._sessions_cache = {}
        return cls._instance

    def _get_db(self):
        """Get database connection lazily."""
        if self._db is None:
            from .database import db
            db.ensure_connected()
            self._db = db.db
        return self._db

    def _get_collection(self):
        """Get the sessions collection."""
        return self._get_db()[SESSIONS_COLLECTION]

    def _load_sessions_from_db(self):
        """Load all sessions from MongoDB into cache."""
        if self._initialized:
            return

        try:
            print(f"[SessionManager] Loading sessions from MongoDB...")
            collection = self._get_collection()
            sessions = list(collection.find({}))

            with self._lock:
                for session in sessions:
                    session_id = session["id"]
                    # Remove MongoDB _id field
                    if "_id" in session:
                        del session["_id"]
                    self._sessions_cache[session_id] = session

            print(f"[SessionManager] Loaded {len(sessions)} sessions from database")
            self._initialized = True
        except Exception as e:
            print(f"[SessionManager] Error loading sessions: {e}")

    def _save_session_to_db(self, session: Dict):
        """Save a session to MongoDB."""
        try:
            collection = self._get_collection()
            # Use upsert to insert or update
            collection.update_one(
                {"id": session["id"]},
                {"$set": session},
                upsert=True
            )
            print(f"[SessionManager] Session {session['id']} saved to database")
        except Exception as e:
            print(f"[SessionManager] Error saving session: {e}")

    def _delete_session_from_db(self, session_id: str):
        """Delete a session from MongoDB."""
        try:
            collection = self._get_collection()
            collection.delete_one({"id": session_id})
            print(f"[SessionManager] Session {session_id} deleted from database")
        except Exception as e:
            print(f"[SessionManager] Error deleting session: {e}")

    def create_session(self, name: str = None) -> Dict:
        """Create a new session."""
        self._load_sessions_from_db()

        session_id = uuid.uuid4().hex[:8]

        # Generate default name if not provided
        if not name:
            name = f"Session {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        session = {
            "id": session_id,
            "name": name,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "tables": [],
            "active_table": None,
            "status": "active"
        }

        with self._lock:
            self._sessions_cache[session_id] = session

        # Persist to MongoDB
        self._save_session_to_db(session)

        print(f"[SessionManager] Created new session: {session_id} ({name})")
        return session

    def get_session(self, session_id: str) -> Optional[Dict]:
        """Get a session by ID."""
        self._load_sessions_from_db()

        with self._lock:
            return self._sessions_cache.get(session_id)

    def update_session(self, session_id: str, session_data: Dict) -> bool:
        """Update session data."""
        self._load_sessions_from_db()

        with self._lock:
            if session_id in self._sessions_cache:
                session_data["updated_at"] = datetime.now().isoformat()
                self._sessions_cache[session_id] = session_data
                self._save_session_to_db(session_data)
                return True
            return False

    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        self._load_sessions_from_db()

        with self._lock:
            if session_id in self._sessions_cache:
                del self._sessions_cache[session_id]
                self._delete_session_from_db(session_id)
                print(f"[SessionManager] Deleted session: {session_id}")
                return True
            return False

    def add_table_to_session(self, session_id: str, table: Dict) -> bool:
        """Add a table to a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                session["tables"].append(table)
                session["updated_at"] = datetime.now().isoformat()
                # Set as active if it's the first table
                if len(session["tables"]) == 1:
                    session["active_table"] = table["table_id"]
                self._save_session_to_db(session)
                print(f"[SessionManager] Added table {table['table_name']} to session {session_id}")
                return True
            return False

    def remove_table_from_session(self, session_id: str, table_id: str) -> Optional[Dict]:
        """Remove a table from a session and return the removed table."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                for i, table in enumerate(session["tables"]):
                    if table["table_id"] == table_id:
                        removed_table = session["tables"].pop(i)
                        session["updated_at"] = datetime.now().isoformat()

                        # Update active table if needed
                        if session["active_table"] == table_id:
                            if session["tables"]:
                                session["active_table"] = session["tables"][0]["table_id"]
                            else:
                                session["active_table"] = None

                        self._save_session_to_db(session)
                        print(f"[SessionManager] Removed table {table_id} from session {session_id}")
                        return removed_table
            return None

    def get_tables(self, session_id: str) -> List[Dict]:
        """Get all tables in a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                return session.get("tables", [])
            return []

    def get_table(self, session_id: str, table_id: str) -> Optional[Dict]:
        """Get a specific table by ID."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                for table in session.get("tables", []):
                    if table["table_id"] == table_id:
                        return table
            return None

    def get_table_by_name(self, session_id: str, table_name: str) -> Optional[Dict]:
        """Get a specific table by name."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                for table in session.get("tables", []):
                    if table["table_name"] == table_name:
                        return table
            return None

    def set_active_table(self, session_id: str, table_id: str) -> bool:
        """Set the active table for a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                # Verify table exists
                for table in session.get("tables", []):
                    if table["table_id"] == table_id:
                        session["active_table"] = table_id
                        session["updated_at"] = datetime.now().isoformat()
                        self._save_session_to_db(session)
                        return True
            return False

    def get_active_table(self, session_id: str) -> Optional[Dict]:
        """Get the active table for a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session and session.get("active_table"):
                for table in session.get("tables", []):
                    if table["table_id"] == session["active_table"]:
                        return table
            return None

    def update_table(self, session_id: str, table_id: str, updates: Dict) -> bool:
        """Update a table's properties."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                for table in session.get("tables", []):
                    if table["table_id"] == table_id:
                        table.update(updates)
                        session["updated_at"] = datetime.now().isoformat()
                        self._save_session_to_db(session)
                        return True
            return False

    def table_name_exists(self, session_id: str, table_name: str) -> bool:
        """Check if a table name already exists in the session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                for table in session.get("tables", []):
                    if table["table_name"].lower() == table_name.lower():
                        return True
            return False

    def get_session_stats(self, session_id: str) -> Dict:
        """Get statistics for a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                tables = session.get("tables", [])
                total_records = sum(t.get("record_count", 0) for t in tables)
                total_columns = sum(t.get("column_count", 0) for t in tables)

                return {
                    "id": session_id,
                    "name": session.get("name", f"Session {session_id}"),
                    "created_at": session.get("created_at"),
                    "updated_at": session.get("updated_at"),
                    "tables_count": len(tables),
                    "total_records": total_records,
                    "total_columns": total_columns,
                    "active_table": session.get("active_table")
                }
            return {}

    def list_sessions(self) -> List[str]:
        """List all active session IDs."""
        self._load_sessions_from_db()

        with self._lock:
            return list(self._sessions_cache.keys())

    def list_all_sessions(self) -> List[Dict]:
        """List all sessions with their details."""
        self._load_sessions_from_db()

        sessions_list = []
        with self._lock:
            for session_id, session in self._sessions_cache.items():
                tables = session.get("tables", [])
                sessions_list.append({
                    "id": session_id,
                    "name": session.get("name", f"Session {session_id}"),
                    "created_at": session.get("created_at"),
                    "updated_at": session.get("updated_at"),
                    "tables_count": len(tables),
                    "total_records": sum(t.get("record_count", 0) for t in tables),
                    "status": session.get("status", "active")
                })

        # Sort by updated_at descending (most recent first)
        sessions_list.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return sessions_list

    def rename_session(self, session_id: str, new_name: str) -> bool:
        """Rename a session."""
        self._load_sessions_from_db()

        with self._lock:
            session = self._sessions_cache.get(session_id)
            if session:
                session["name"] = new_name
                session["updated_at"] = datetime.now().isoformat()
                self._save_session_to_db(session)
                print(f"[SessionManager] Renamed session {session_id} to '{new_name}'")
                return True
            return False


# Create singleton session manager instance
session_manager = SessionManager()
