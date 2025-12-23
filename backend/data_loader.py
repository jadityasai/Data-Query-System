"""
Data Loader module for Excel file processing.
Handles reading Excel files, applying schema, and loading data to MongoDB.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple, Any
import os

from .config import config
from .database import db
from .llm_service import llm_service
from .vector_store import vector_store
from .table_manager import table_manager
from .session_manager import session_manager


class DataLoader:
    """Handles Excel file processing and data loading."""

    def __init__(self):
        """Initialize data loader."""
        pass

    def read_excel(self, file_path: str) -> Tuple[pd.DataFrame, Dict[str, List]]:
        """
        Read Excel file and extract column samples.

        Args:
            file_path: Path to the Excel file

        Returns:
            Tuple of (DataFrame, dict of column samples)
        """
        try:
            print(f"\n[DataLoader] Reading Excel file: {file_path}")
            # Read Excel file
            df = pd.read_excel(file_path)
            print(f"[DataLoader] Excel loaded: {len(df)} rows, {len(df.columns)} columns")
            print(f"[DataLoader] Columns: {list(df.columns)}")

            # Extract sample values for each column (first 5 non-null values)
            sample_data = {}
            for col in df.columns:
                # Get non-null values
                non_null = df[col].dropna()
                samples = non_null.head(5).tolist()
                sample_data[col] = samples

            print(f"[DataLoader] Sample data extracted for {len(sample_data)} columns")
            return df, sample_data

        except Exception as e:
            print(f"[DataLoader] ERROR reading Excel file: {e}")
            raise

    def extract_unique_values(self, df: pd.DataFrame, max_values: int = 20) -> Dict[str, List]:
        """
        Extract unique values for each column (for the values collection).

        Args:
            df: DataFrame to extract values from
            max_values: Maximum unique values to extract per column

        Returns:
            Dict mapping column names to lists of unique values
        """
        print(f"\n[DataLoader] Extracting unique values (max {max_values} per column)")
        unique_values = {}

        for col in df.columns:
            # Get unique non-null values
            non_null = df[col].dropna().unique()

            # Convert to list and limit
            values = []
            for v in non_null[:max_values]:
                # Convert to string for consistent handling
                str_val = str(v)
                # Skip very long values (likely not categorical)
                if len(str_val) <= 100:
                    values.append(v)

            unique_values[col] = values
            print(f"[DataLoader]   - {col}: {len(values)} unique values")

        return unique_values

    def apply_schema(self, df: pd.DataFrame, schema: Dict) -> pd.DataFrame:
        """
        Apply inferred schema to DataFrame, converting columns to appropriate types.

        Args:
            df: Input DataFrame
            schema: Schema dict with column types

        Returns:
            DataFrame with converted types
        """
        df_converted = df.copy()

        for col, col_info in schema.items():
            if col not in df_converted.columns:
                continue

            col_type = col_info.get("type", "string")

            try:
                if col_type == "datetime":
                    df_converted[col] = pd.to_datetime(df_converted[col], errors='coerce')
                elif col_type == "integer":
                    # First convert to numeric, then to nullable integer
                    numeric_vals = pd.to_numeric(df_converted[col], errors='coerce')
                    # Check if all valid values are actually integers
                    if numeric_vals.dropna().apply(lambda x: x == int(x) if pd.notna(x) else True).all():
                        df_converted[col] = numeric_vals.astype('Int64')
                    else:
                        # Keep as float if values aren't true integers
                        df_converted[col] = numeric_vals
                elif col_type == "float":
                    df_converted[col] = pd.to_numeric(df_converted[col], errors='coerce')
                elif col_type == "boolean":
                    df_converted[col] = df_converted[col].astype(bool)
                else:
                    df_converted[col] = df_converted[col].astype(str)
                    # Replace 'nan' strings with None
                    df_converted[col] = df_converted[col].replace(['nan', 'None', '', 'NaN', 'NaT'], None)

            except Exception as e:
                print(f"Warning: Error converting column {col} to {col_type}: {e}. Keeping original type.")
                # Keep original type on error

        return df_converted

    def dataframe_to_documents(self, df: pd.DataFrame) -> List[Dict]:
        """
        Convert DataFrame to list of MongoDB documents.

        Args:
            df: DataFrame to convert

        Returns:
            List of document dicts
        """
        documents = []

        for _, row in df.iterrows():
            doc = {}
            for col in df.columns:
                value = row[col]

                # Handle pandas NA/NaN values
                if pd.isna(value):
                    doc[col] = None
                elif isinstance(value, pd.Timestamp):
                    doc[col] = value.to_pydatetime()
                elif isinstance(value, np.integer):
                    doc[col] = int(value)
                elif isinstance(value, np.floating):
                    doc[col] = float(value)
                elif isinstance(value, np.bool_):
                    doc[col] = bool(value)
                else:
                    doc[col] = value

            documents.append(doc)

        return documents

    def load_to_mongo(
        self,
        collection_name: str,
        documents: List[Dict],
        schema: Dict
    ) -> int:
        """
        Load documents to MongoDB collection.

        Args:
            collection_name: Name of the collection
            documents: List of documents to insert
            schema: Schema for creating indexes

        Returns:
            Number of documents inserted
        """
        try:
            # Create collection
            db.create_collection(collection_name)

            # Insert documents
            count = db.insert_documents(collection_name, documents)

            # Create indexes on date and cost fields
            for col, col_info in schema.items():
                col_type = col_info.get("type", "")
                col_format = col_info.get("format", "")

                if col_type == "datetime":
                    db.create_index(collection_name, col, ascending=False)
                elif col_format == "currency":
                    db.create_index(collection_name, col, ascending=False)

            return count

        except Exception as e:
            print(f"Error loading to MongoDB: {e}")
            raise

    def process_upload(
        self,
        session_id: str,
        file_path: str,
        filename: str,
        custom_table_name: str = None,
        llm_provider: str = "openai"
    ) -> Dict:
        """
        Full upload processing pipeline.

        Args:
            session_id: Session identifier
            file_path: Path to the uploaded file
            filename: Original filename
            custom_table_name: Optional custom table name
            llm_provider: LLM provider for schema inference

        Returns:
            Dict with upload results
        """
        try:
            # Step 1: Read Excel file
            print(f"\n[DataLoader] ===== STEP 1: Reading Excel file =====")
            df, sample_data = self.read_excel(file_path)

            if df.empty:
                return {
                    "success": False,
                    "error": "Excel file is empty"
                }

            # Step 2: Infer schema using LLM
            print(f"\n[DataLoader] ===== STEP 2: Inferring schema using {llm_provider} =====")
            schema_result = llm_service.infer_schema(sample_data, llm_provider)

            if not schema_result:
                return {
                    "success": False,
                    "error": "Failed to infer schema"
                }

            # Extract schema and table description
            schema = schema_result.get("schema", schema_result)
            table_description = schema_result.get("table_description", "Data table")
            print(f"[DataLoader] Table description: {table_description}")
            print(f"[DataLoader] Schema inferred for {len(schema)} columns")
            for col, info in schema.items():
                print(f"  - {col}: type={info.get('type')}, format={info.get('format', 'N/A')}")
                if info.get('description'):
                    print(f"    Description: {info.get('description')[:50]}...")

            # Step 3: Apply schema to DataFrame
            print(f"\n[DataLoader] ===== STEP 3: Applying schema to DataFrame =====")
            df_converted = self.apply_schema(df, schema)
            print(f"[DataLoader] Schema applied successfully")

            # Step 4: Convert to documents
            print(f"\n[DataLoader] ===== STEP 4: Converting to MongoDB documents =====")
            documents = self.dataframe_to_documents(df_converted)
            print(f"[DataLoader] Converted {len(documents)} documents")

            # Step 5: Create table entry
            print(f"\n[DataLoader] ===== STEP 5: Creating table entry =====")
            table = table_manager.add_table(
                session_id=session_id,
                filename=filename,
                file_path=file_path,
                schema=schema,
                record_count=len(documents),
                custom_name=custom_table_name,
                table_description=table_description
            )
            print(f"[DataLoader] Table created: {table['table_name']} (ID: {table['table_id']})")

            # Step 6: Ensure ChromaDB collections exist
            print(f"\n[DataLoader] ===== STEP 6: Creating ChromaDB collections =====")
            vector_store.create_collections(session_id)

            # Step 7: Load to MongoDB
            print(f"\n[DataLoader] ===== STEP 7: Loading data to MongoDB =====")
            inserted_count = self.load_to_mongo(
                collection_name=table["mongo_collection"],
                documents=documents,
                schema=schema
            )
            print(f"[DataLoader] Inserted {inserted_count} documents to MongoDB")

            # Step 8: Embed table in ChromaDB
            print(f"\n[DataLoader] ===== STEP 8: Embedding table in ChromaDB =====")
            vector_store.embed_table(
                session_id=session_id,
                table_info=table,
                schema=schema,
                sample_data=sample_data
            )

            # Step 9: Embed columns in ChromaDB
            print(f"\n[DataLoader] ===== STEP 9: Embedding columns in ChromaDB =====")
            columns_embedded = vector_store.embed_columns(
                session_id=session_id,
                table_info=table,
                schema=schema,
                sample_data=sample_data
            )
            print(f"[DataLoader] Embedded {columns_embedded} columns in ChromaDB")

            # Step 10: Extract and embed unique values for each column
            print(f"\n[DataLoader] ===== STEP 10: Extracting and embedding column values =====")
            unique_values = self.extract_unique_values(df)
            values_embedded = vector_store.embed_column_values(
                session_id=session_id,
                table_info=table,
                schema=schema,
                sample_data=unique_values
            )
            print(f"[DataLoader] Embedded values for {values_embedded} columns")

            print(f"\n[DataLoader] ===== UPLOAD COMPLETE =====")
            return {
                "success": True,
                "session_id": session_id,
                "table": table,
                "record_count": inserted_count,
                "columns_indexed": columns_embedded,
                "message": f"Successfully loaded {inserted_count} records into table '{table['table_name']}'"
            }

        except Exception as e:
            print(f"[DataLoader] ERROR processing upload: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e)
            }

    def delete_table_data(self, session_id: str, table_id: str) -> Dict:
        """
        Delete all data associated with a table.

        Args:
            session_id: Session identifier
            table_id: Table identifier

        Returns:
            Dict with deletion results
        """
        try:
            # Get table info
            table = table_manager.get_table(session_id, table_id)

            if not table:
                return {
                    "success": False,
                    "error": "Table not found"
                }

            # Delete from ChromaDB
            vector_store.delete_table_embedding(session_id, table["table_name"])

            # Delete from MongoDB
            db.drop_collection(table["mongo_collection"])

            # Delete from session (handled by table_manager)
            deleted_table = table_manager.delete_table(session_id, table_id)

            return {
                "success": True,
                "deleted_table": deleted_table["table_name"] if deleted_table else None
            }

        except Exception as e:
            print(f"Error deleting table: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def clear_session_data(self, session_id: str) -> Dict:
        """
        Clear all data for a session.

        Args:
            session_id: Session identifier

        Returns:
            Dict with cleanup results
        """
        try:
            # Get all tables
            tables = table_manager.list_tables(session_id)
            deleted_count = 0

            # Delete each table's data
            for table in tables:
                # Delete from MongoDB
                db.drop_collection(table["mongo_collection"])
                deleted_count += 1

            # Delete ChromaDB collections
            vector_store.delete_collections(session_id)

            # Delete session
            session_manager.delete_session(session_id)

            # Clean up uploaded files
            upload_dir = os.path.join(config.UPLOAD_FOLDER, session_id)
            if os.path.exists(upload_dir):
                import shutil
                shutil.rmtree(upload_dir)

            return {
                "success": True,
                "deleted": {
                    "tables": deleted_count,
                    "mongo_collections": deleted_count,
                    "chroma_collections": 2,
                    "files": deleted_count
                }
            }

        except Exception as e:
            print(f"Error clearing session: {e}")
            return {
                "success": False,
                "error": str(e)
            }


# Create singleton data loader instance
data_loader = DataLoader()
