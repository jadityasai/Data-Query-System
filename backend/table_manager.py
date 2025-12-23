"""
Table Manager module for managing multiple tables within sessions.
Handles table creation, retrieval, deletion, and metadata management.
"""

import uuid
from datetime import datetime
from typing import Dict, Optional, List
import os

from .session_manager import session_manager
from .database import db
from .config import config


class TableManager:
    """Manages tables within user sessions."""

    def __init__(self):
        """Initialize table manager."""
        self.session_manager = session_manager

    def generate_table_id(self) -> str:
        """Generate a unique table ID."""
        return f"tbl_{uuid.uuid4().hex[:8]}"

    def create_table_name(self, filename: str, custom_name: str = None) -> str:
        """Create a table name from filename or custom name."""
        if custom_name:
            # Sanitize custom name
            return self._sanitize_table_name(custom_name)

        # Extract name from filename
        base_name = os.path.splitext(filename)[0]
        return self._sanitize_table_name(base_name)

    def _sanitize_table_name(self, name: str) -> str:
        """Sanitize table name to be valid for MongoDB collection names."""
        # Replace spaces and special characters with underscores
        sanitized = name.lower().strip()
        sanitized = ''.join(c if c.isalnum() or c == '_' else '_' for c in sanitized)
        # Remove consecutive underscores
        while '__' in sanitized:
            sanitized = sanitized.replace('__', '_')
        # Remove leading/trailing underscores
        sanitized = sanitized.strip('_')
        return sanitized or "table"

    def add_table(
        self,
        session_id: str,
        filename: str,
        file_path: str,
        schema: Dict,
        record_count: int,
        custom_name: str = None,
        table_description: str = None
    ) -> Dict:
        """Add a new table to a session."""
        # Generate table ID and name
        table_id = self.generate_table_id()
        table_name = self.create_table_name(filename, custom_name)

        # Check for duplicate names
        if self.session_manager.table_name_exists(session_id, table_name):
            # Append number to make unique
            counter = 1
            while self.session_manager.table_name_exists(session_id, f"{table_name}_{counter}"):
                counter += 1
            table_name = f"{table_name}_{counter}"

        # Create table metadata
        table = {
            "table_id": table_id,
            "table_name": table_name,
            "original_filename": filename,
            "file_path": file_path,
            "mongo_collection": f"{session_id}_{table_name}",
            "chroma_collection_tables": f"tables_{session_id}",
            "chroma_collection_columns": f"columns_{session_id}",
            "schema": schema,
            "table_description": table_description or "Data table",
            "record_count": record_count,
            "column_count": len(schema),
            "uploaded_at": datetime.now().isoformat(),
            "status": "loaded"
        }

        # Add to session
        self.session_manager.add_table_to_session(session_id, table)

        return table

    def get_table(self, session_id: str, table_id: str) -> Optional[Dict]:
        """Get a table by ID."""
        return self.session_manager.get_table(session_id, table_id)

    def get_table_by_name(self, session_id: str, table_name: str) -> Optional[Dict]:
        """Get a table by name."""
        return self.session_manager.get_table_by_name(session_id, table_name)

    def list_tables(self, session_id: str) -> List[Dict]:
        """List all tables in a session."""
        tables = self.session_manager.get_tables(session_id)

        # Get active table
        session = self.session_manager.get_session(session_id)
        active_table_id = session.get("active_table") if session else None

        # Add is_active flag
        for table in tables:
            table["is_active"] = table["table_id"] == active_table_id

        return tables

    def delete_table(self, session_id: str, table_id: str) -> Optional[Dict]:
        """Delete a table and return the deleted table info."""
        # Get table info before deletion
        table = self.get_table(session_id, table_id)

        if not table:
            return None

        # Remove from session
        removed_table = self.session_manager.remove_table_from_session(session_id, table_id)

        if removed_table:
            # Drop MongoDB collection
            db.drop_collection(removed_table["mongo_collection"])

            # Delete uploaded file if exists
            if os.path.exists(removed_table.get("file_path", "")):
                try:
                    os.remove(removed_table["file_path"])
                except Exception as e:
                    print(f"Error deleting file: {e}")

        return removed_table

    def rename_table(self, session_id: str, table_id: str, new_name: str) -> bool:
        """Rename a table (display name only)."""
        new_name = self._sanitize_table_name(new_name)

        # Check for duplicate names
        existing = self.get_table_by_name(session_id, new_name)
        if existing and existing["table_id"] != table_id:
            return False

        return self.session_manager.update_table(
            session_id,
            table_id,
            {"table_name": new_name}
        )

    def set_active_table(self, session_id: str, table_id: str) -> bool:
        """Set the active table for queries."""
        return self.session_manager.set_active_table(session_id, table_id)

    def get_active_table(self, session_id: str) -> Optional[Dict]:
        """Get the currently active table."""
        return self.session_manager.get_active_table(session_id)

    def get_table_schema(self, session_id: str, table_id: str) -> Optional[Dict]:
        """Get the schema of a table."""
        table = self.get_table(session_id, table_id)
        if table:
            return table.get("schema")
        return None

    def get_all_table_names(self, session_id: str) -> List[str]:
        """Get all table names in a session."""
        tables = self.list_tables(session_id)
        return [t["table_name"] for t in tables]

    def get_mongo_collection_name(self, session_id: str, table_id: str) -> Optional[str]:
        """Get the MongoDB collection name for a table."""
        table = self.get_table(session_id, table_id)
        if table:
            return table.get("mongo_collection")
        return None

    def update_table_status(self, session_id: str, table_id: str, status: str) -> bool:
        """Update the status of a table."""
        return self.session_manager.update_table(
            session_id,
            table_id,
            {"status": status}
        )

    def update_table_description(self, session_id: str, table_id: str, description: str) -> bool:
        """Update the table description."""
        return self.session_manager.update_table(
            session_id,
            table_id,
            {"table_description": description}
        )

    def update_column_description(
        self,
        session_id: str,
        table_id: str,
        column_name: str,
        description: str
    ) -> bool:
        """Update a single column's description in the schema."""
        table = self.get_table(session_id, table_id)
        if not table:
            return False

        schema = table.get("schema", {})
        if column_name not in schema:
            return False

        schema[column_name]["description"] = description

        return self.session_manager.update_table(
            session_id,
            table_id,
            {"schema": schema}
        )

    def update_schema(self, session_id: str, table_id: str, schema: Dict) -> bool:
        """Update the entire schema for a table."""
        return self.session_manager.update_table(
            session_id,
            table_id,
            {"schema": schema}
        )

    def get_tables_summary(self, session_id: str) -> Dict:
        """Get a summary of all tables in a session."""
        tables = self.list_tables(session_id)

        return {
            "total_tables": len(tables),
            "total_records": sum(t.get("record_count", 0) for t in tables),
            "total_columns": sum(t.get("column_count", 0) for t in tables),
            "tables": [
                {
                    "table_id": t["table_id"],
                    "table_name": t["table_name"],
                    "record_count": t.get("record_count", 0),
                    "column_count": t.get("column_count", 0),
                    "is_active": t.get("is_active", False),
                    "table_description": t.get("table_description", "Data table")
                }
                for t in tables
            ]
        }


# Create singleton table manager instance
table_manager = TableManager()
