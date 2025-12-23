"""
Vector Store module for ChromaDB operations.
Implements three-level semantic search: tables, columns, and values collections.
"""

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional
import os

from .config import config
from .embedding_service import embedding_service


class VectorStore:
    """ChromaDB vector store for semantic search."""

    def __init__(self):
        """Initialize ChromaDB client."""
        # Ensure persist directory exists
        os.makedirs(config.CHROMA_PERSIST_DIR, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=config.CHROMA_PERSIST_DIR,
            settings=Settings(anonymized_telemetry=False)
        )
        self.embedding_service = embedding_service

    # ==================== COLLECTION MANAGEMENT ====================

    def create_collections(self, session_id: str) -> Dict[str, bool]:
        """
        Create tables, columns, and values collections for a session.

        Args:
            session_id: The session identifier

        Returns:
            Dict with creation status for each collection
        """
        print(f"\n[VectorStore] Creating ChromaDB collections for session: {session_id}")
        results = {"tables": False, "columns": False, "values": False}

        try:
            # Collection 1: Tables
            self.client.get_or_create_collection(
                name=f"tables_{session_id}",
                metadata={"description": "Table-level embeddings for semantic search"}
            )
            results["tables"] = True
            print(f"[VectorStore] Created tables collection: tables_{session_id}")
        except Exception as e:
            print(f"[VectorStore] ERROR creating tables collection: {e}")

        try:
            # Collection 2: Columns
            self.client.get_or_create_collection(
                name=f"columns_{session_id}",
                metadata={"description": "Column-level embeddings for semantic search"}
            )
            results["columns"] = True
            print(f"[VectorStore] Created columns collection: columns_{session_id}")
        except Exception as e:
            print(f"[VectorStore] ERROR creating columns collection: {e}")

        try:
            # Collection 3: Values (possible values for columns)
            self.client.get_or_create_collection(
                name=f"values_{session_id}",
                metadata={"description": "Column value embeddings for semantic search"}
            )
            results["values"] = True
            print(f"[VectorStore] Created values collection: values_{session_id}")
        except Exception as e:
            print(f"[VectorStore] ERROR creating values collection: {e}")

        return results

    def delete_collections(self, session_id: str) -> Dict[str, bool]:
        """
        Delete all collections when session ends.

        Args:
            session_id: The session identifier

        Returns:
            Dict with deletion status for each collection
        """
        results = {"tables": False, "columns": False, "values": False}

        try:
            self.client.delete_collection(f"tables_{session_id}")
            results["tables"] = True
            print(f"[VectorStore] Deleted tables collection: tables_{session_id}")
        except Exception as e:
            print(f"[VectorStore] Error deleting tables collection: {e}")

        try:
            self.client.delete_collection(f"columns_{session_id}")
            results["columns"] = True
            print(f"[VectorStore] Deleted columns collection: columns_{session_id}")
        except Exception as e:
            print(f"[VectorStore] Error deleting columns collection: {e}")

        try:
            self.client.delete_collection(f"values_{session_id}")
            results["values"] = True
            print(f"[VectorStore] Deleted values collection: values_{session_id}")
        except Exception as e:
            print(f"[VectorStore] Error deleting values collection: {e}")

        return results

    # ==================== TABLE EMBEDDINGS ====================

    def embed_table(
        self,
        session_id: str,
        table_info: Dict,
        schema: Dict,
        sample_data: Dict
    ) -> bool:
        """
        Embed table information into tables collection.

        Args:
            session_id: The session identifier
            table_info: Table metadata (table_id, table_name, etc.)
            schema: Table schema with column types
            sample_data: Sample values for each column

        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"\n[VectorStore] Embedding table: {table_info['table_name']}")
            collection = self.client.get_collection(f"tables_{session_id}")

            # Create rich table description
            doc_text = self._create_table_description(table_info, schema, sample_data)
            print(f"[VectorStore] Table description created ({len(doc_text)} chars)")

            # Get embedding
            print(f"[VectorStore] Getting embedding from OpenAI...")
            embedding = self.embedding_service.get_embedding(doc_text)
            print(f"[VectorStore] Embedding received (dim: {len(embedding)})")

            # Ensure no None values in metadata
            record_count = table_info.get("record_count") or 0

            # Add to collection
            collection.add(
                documents=[doc_text],
                embeddings=[embedding],
                ids=[f"{session_id}_{table_info['table_name']}"],
                metadatas=[{
                    "session_id": session_id,
                    "table_id": table_info["table_id"],
                    "table_name": table_info["table_name"],
                    "mongo_collection": table_info["mongo_collection"],
                    "record_count": int(record_count),
                    "column_count": len(schema)
                }]
            )
            print(f"[VectorStore] Table embedded successfully")

            return True

        except Exception as e:
            print(f"[VectorStore] ERROR embedding table: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _create_table_description(
        self,
        table_info: Dict,
        schema: Dict,
        sample_data: Dict
    ) -> str:
        """Create rich text description for a table."""
        columns = list(schema.keys())

        # Group columns by type
        date_cols = [c for c, info in schema.items() if info.get("type") == "datetime"]
        cost_cols = [c for c, info in schema.items() if info.get("format") == "currency"]
        status_cols = [c for c in columns if "status" in c.lower()]
        id_cols = [c for c in columns if any(x in c.lower() for x in ["id", "ref", "#", "number"])]

        # Get LLM-generated table description
        llm_description = table_info.get('table_description', '')

        # Get column descriptions
        column_descriptions = []
        for col, info in schema.items():
            col_desc = info.get("description", "")
            if col_desc:
                column_descriptions.append(f"  - {col}: {col_desc}")

        description = f"""
Table: {table_info['table_name']}
Description: {llm_description}
Original File: {table_info.get('original_filename', 'N/A')}
Record Count: {table_info.get('record_count', 0)}

All Columns ({len(columns)}): {', '.join(columns)}

Column Descriptions:
{chr(10).join(column_descriptions[:10]) if column_descriptions else 'N/A'}

Date/Time Columns: {', '.join(date_cols) if date_cols else 'None'}
Cost/Currency Columns: {', '.join(cost_cols) if cost_cols else 'None'}
Status Columns: {', '.join(status_cols) if status_cols else 'None'}
ID/Reference Columns: {', '.join(id_cols) if id_cols else 'None'}

This table contains data about {self._infer_table_purpose(table_info['table_name'], columns)}.
"""

        return description.strip()

    def _infer_table_purpose(self, table_name: str, columns: List[str]) -> str:
        """Infer table purpose from name and columns."""
        name_lower = table_name.lower()
        cols_lower = ' '.join(columns).lower()

        if any(word in name_lower or word in cols_lower for word in ["shipment", "carrier", "tracking", "delivery"]):
            return "shipments, logistics, deliveries, carriers, and shipping costs"
        elif any(word in name_lower or word in cols_lower for word in ["order", "purchase"]):
            return "orders, purchases, transactions, and sales"
        elif any(word in name_lower or word in cols_lower for word in ["inventory", "stock", "warehouse"]):
            return "inventory, stock levels, and warehouse management"
        elif any(word in name_lower or word in cols_lower for word in ["customer", "client"]):
            return "customers, clients, and contact information"
        elif any(word in name_lower or word in cols_lower for word in ["product", "item", "sku"]):
            return "products, items, and catalog information"
        elif any(word in name_lower or word in cols_lower for word in ["employee", "staff", "hr"]):
            return "employees, staff, and human resources data"
        else:
            return f"{table_name} related data and records"

    # ==================== COLUMN EMBEDDINGS ====================

    def embed_columns(
        self,
        session_id: str,
        table_info: Dict,
        schema: Dict,
        sample_data: Dict
    ) -> int:
        """
        Embed all columns into columns collection.

        Args:
            session_id: The session identifier
            table_info: Table metadata
            schema: Table schema with column types
            sample_data: Sample values for each column

        Returns:
            Number of columns embedded
        """
        try:
            print(f"\n[VectorStore] Embedding {len(schema)} columns for table: {table_info['table_name']}")
            collection = self.client.get_collection(f"columns_{session_id}")

            documents = []
            ids = []
            metadatas = []

            for col_name, col_info in schema.items():
                # Create rich column description
                doc_text = self._create_column_description(
                    table_info["table_name"],
                    col_name,
                    col_info,
                    sample_data.get(col_name, [])
                )

                documents.append(doc_text)
                ids.append(f"{session_id}_{table_info['table_name']}_{col_name}")

                # Ensure no None values in metadata (ChromaDB doesn't accept None)
                data_type = col_info.get("type") or "string"
                format_val = col_info.get("format") or ""
                nullable_val = col_info.get("nullable")
                nullable_str = "true" if nullable_val is True or nullable_val is None else "false"
                description = col_info.get("description") or ""

                metadatas.append({
                    "session_id": session_id,
                    "table_id": table_info["table_id"],
                    "table_name": table_info["table_name"],
                    "column_name": col_name,
                    "full_column_name": f"{table_info['table_name']}.{col_name}",
                    "data_type": data_type,
                    "format": format_val,
                    "nullable": nullable_str,
                    "description": description
                })

            # Batch embed all columns
            print(f"[VectorStore] Getting batch embeddings from OpenAI for {len(documents)} columns...")
            embeddings = self.embedding_service.get_embeddings_batch(documents)
            print(f"[VectorStore] Embeddings received for {len(embeddings)} columns")

            # Add to collection
            collection.add(
                documents=documents,
                embeddings=embeddings,
                ids=ids,
                metadatas=metadatas
            )
            print(f"[VectorStore] All {len(documents)} columns embedded successfully")

            return len(documents)

        except Exception as e:
            print(f"[VectorStore] ERROR embedding columns: {e}")
            import traceback
            traceback.print_exc()
            return 0

    def _create_column_description(
        self,
        table_name: str,
        col_name: str,
        col_info: Dict,
        samples: List
    ) -> str:
        """Create rich text description for a column."""
        # Filter out None values and convert to strings
        samples_str = ", ".join(str(s) for s in samples[:5] if s is not None)

        # Get LLM-generated description
        llm_description = col_info.get('description', '')

        description = f"""
Column: {col_name}
Table: {table_name}
Full Name: {table_name}.{col_name}
Description: {llm_description if llm_description else 'N/A'}
Data Type: {col_info.get('type', 'string')}
Format: {col_info.get('format', 'N/A')}
Nullable: {col_info.get('nullable', True)}
Sample Values: {samples_str if samples_str else 'N/A'}

{self._get_semantic_hints(col_name, col_info.get('type', 'string'))}
"""

        return description.strip()

    def _get_semantic_hints(self, col_name: str, data_type: str) -> str:
        """Generate semantic hints to improve search relevance."""
        col_lower = col_name.lower()
        hints = []

        if any(word in col_lower for word in ["cost", "price", "amount", "total", "charge", "fee", "expense"]):
            hints.append("This field contains monetary/cost/price/expense/financial information.")
        if any(word in col_lower for word in ["date", "time", "created", "updated", "ship", "deliver", "eta", "etd"]):
            hints.append("This field contains date/time/temporal information.")
        if "status" in col_lower or "state" in col_lower:
            hints.append("This field contains status/state/condition information.")
        if any(word in col_lower for word in ["carrier", "shipping", "logistics", "freight"]):
            hints.append("This field contains carrier/shipping company/logistics information.")
        if any(word in col_lower for word in ["id", "ref", "#", "number", "code", "key"]):
            hints.append("This field contains identifier/reference/code information.")
        if any(word in col_lower for word in ["name", "company", "customer", "client", "vendor"]):
            hints.append("This field contains name/entity/company information.")
        if any(word in col_lower for word in ["address", "location", "city", "country", "zip", "postal"]):
            hints.append("This field contains location/address/geographic information.")
        if any(word in col_lower for word in ["quantity", "count", "qty", "units", "weight", "volume"]):
            hints.append("This field contains quantity/measurement information.")
        if any(word in col_lower for word in ["email", "phone", "contact", "fax"]):
            hints.append("This field contains contact information.")
        if any(word in col_lower for word in ["track", "tracking"]):
            hints.append("This field contains tracking/shipment tracking information.")

        return " ".join(hints) if hints else "General data field."

    # ==================== VALUE EMBEDDINGS ====================

    def embed_column_values(
        self,
        session_id: str,
        table_info: Dict,
        schema: Dict,
        sample_data: Dict
    ) -> int:
        """
        Embed unique values for each column into values collection.
        Stores top unique values for categorical/string columns.

        Args:
            session_id: The session identifier
            table_info: Table metadata
            schema: Table schema with column types
            sample_data: Sample/unique values for each column

        Returns:
            Number of value entries embedded
        """
        try:
            print(f"\n[VectorStore] Embedding column values for table: {table_info['table_name']}")
            collection = self.client.get_or_create_collection(f"values_{session_id}")

            documents = []
            ids = []
            metadatas = []

            for col_name, values in sample_data.items():
                col_info = schema.get(col_name, {})
                col_type = col_info.get("type", "string")

                # Get unique non-null values
                unique_values = []
                seen = set()
                for v in values:
                    if v is not None and str(v) not in seen:
                        unique_values.append(str(v))
                        seen.add(str(v))
                    if len(unique_values) >= 10:  # Store up to 10 unique values
                        break

                if not unique_values:
                    continue

                # Create document text for this column's values
                values_str = ", ".join(unique_values[:10])
                doc_text = f"""
Column: {col_name}
Table: {table_info['table_name']}
Full Name: {table_info['table_name']}.{col_name}
Data Type: {col_type}
Possible Values: {values_str}
Value Count: {len(unique_values)}
"""

                documents.append(doc_text.strip())
                ids.append(f"{session_id}_{table_info['table_name']}_{col_name}_values")
                metadatas.append({
                    "session_id": session_id,
                    "table_id": table_info["table_id"],
                    "table_name": table_info["table_name"],
                    "column_name": col_name,
                    "full_column_name": f"{table_info['table_name']}.{col_name}",
                    "data_type": col_type,
                    "values": values_str,
                    "value_count": len(unique_values)
                })

            if not documents:
                print(f"[VectorStore] No values to embed")
                return 0

            # Batch embed all values
            print(f"[VectorStore] Getting batch embeddings for {len(documents)} column value sets...")
            embeddings = self.embedding_service.get_embeddings_batch(documents)

            # Add to collection
            collection.add(
                documents=documents,
                embeddings=embeddings,
                ids=ids,
                metadatas=metadatas
            )
            print(f"[VectorStore] Embedded values for {len(documents)} columns")

            return len(documents)

        except Exception as e:
            print(f"[VectorStore] ERROR embedding column values: {e}")
            import traceback
            traceback.print_exc()
            return 0

    def get_values_for_columns(
        self,
        session_id: str,
        column_names: List[str]
    ) -> Dict[str, List[str]]:
        """
        Retrieve stored values for specific columns.

        Args:
            session_id: The session identifier
            column_names: List of full column names (table.column format)

        Returns:
            Dict mapping column names to their possible values
        """
        try:
            print(f"\n[VectorStore] Retrieving values for {len(column_names)} columns")
            collection = self.client.get_collection(f"values_{session_id}")

            values_dict = {}

            for col_name in column_names:
                # Query by full column name
                try:
                    results = collection.get(
                        where={"full_column_name": col_name}
                    )

                    if results["metadatas"]:
                        values_str = results["metadatas"][0].get("values", "")
                        if values_str:
                            values_dict[col_name] = [v.strip() for v in values_str.split(",")]
                            print(f"[VectorStore]   - {col_name}: {len(values_dict[col_name])} values")
                except Exception as e:
                    print(f"[VectorStore]   - {col_name}: Error retrieving values: {e}")
                    continue

            print(f"[VectorStore] Retrieved values for {len(values_dict)} columns")
            return values_dict

        except Exception as e:
            print(f"[VectorStore] ERROR retrieving column values: {e}")
            return {}

    # ==================== SEARCH OPERATIONS ====================

    def search_tables(
        self,
        session_id: str,
        query: str,
        top_k: int = None
    ) -> List[Dict]:
        """
        Search for top-k relevant tables based on query.
        Returns ALL tables if total tables < top_k.

        Args:
            session_id: The session identifier
            query: Natural language query
            top_k: Maximum number of tables to return (default from config)

        Returns:
            List of relevant tables with scores
        """
        if top_k is None:
            top_k = config.TOP_K_TABLES

        try:
            collection = self.client.get_collection(f"tables_{session_id}")

            # Get total count
            total_tables = collection.count()

            if total_tables == 0:
                return []

            # Adjust top_k if fewer tables exist
            actual_k = min(top_k, total_tables)

            # Embed the query
            query_embedding = self.embedding_service.get_embedding(query)

            # Search
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=actual_k
            )

            # Format results
            tables = []
            for i, metadata in enumerate(results["metadatas"][0]):
                tables.append({
                    "table_id": metadata["table_id"],
                    "table_name": metadata["table_name"],
                    "mongo_collection": metadata["mongo_collection"],
                    "record_count": metadata.get("record_count", 0),
                    "column_count": metadata.get("column_count", 0),
                    "relevance_score": round(1 - results["distances"][0][i], 4)
                })

            return tables

        except Exception as e:
            print(f"Error searching tables: {e}")
            return []

    def search_columns(
        self,
        session_id: str,
        query: str,
        table_names: List[str],
        top_k: int = None
    ) -> List[Dict]:
        """
        Search for top-k relevant columns from specified tables.
        Returns ALL columns if total columns in filtered tables < top_k.

        Args:
            session_id: The session identifier
            query: Natural language query
            table_names: List of table names to search in
            top_k: Maximum number of columns to return (default from config)

        Returns:
            List of relevant columns with scores
        """
        if top_k is None:
            top_k = config.TOP_K_COLUMNS

        try:
            collection = self.client.get_collection(f"columns_{session_id}")

            # Build filter for specified tables
            if len(table_names) == 1:
                where_filter = {"table_name": table_names[0]}
            else:
                where_filter = {"table_name": {"$in": table_names}}

            # Embed the query
            query_embedding = self.embedding_service.get_embedding(query)

            # Search with filter - get more than needed to handle filtering
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=100,  # Get more to account for filtering
                where=where_filter
            )

            # Format results
            columns = []
            for i, metadata in enumerate(results["metadatas"][0]):
                nullable_val = metadata.get("nullable", "true")
                is_nullable = nullable_val == "true" if isinstance(nullable_val, str) else bool(nullable_val)

                columns.append({
                    "table_name": metadata["table_name"],
                    "column_name": metadata["column_name"],
                    "full_column_name": metadata["full_column_name"],
                    "data_type": metadata.get("data_type", "string"),
                    "format": metadata.get("format", ""),
                    "nullable": is_nullable,
                    "relevance_score": round(1 - results["distances"][0][i], 4)
                })

            # Return top_k or all if fewer exist
            actual_k = min(top_k, len(columns))
            return columns[:actual_k]

        except Exception as e:
            print(f"Error searching columns: {e}")
            return []

    def two_level_search(
        self,
        session_id: str,
        query: str,
        top_k_tables: int = None,
        top_k_columns: int = None
    ) -> Dict:
        """
        Perform two-level semantic search: tables first, then columns.

        Args:
            session_id: The session identifier
            query: Natural language query
            top_k_tables: Max tables to retrieve
            top_k_columns: Max columns to retrieve

        Returns:
            Dict with relevant tables and columns
        """
        if top_k_tables is None:
            top_k_tables = config.TOP_K_TABLES
        if top_k_columns is None:
            top_k_columns = config.TOP_K_COLUMNS

        print(f"\n[VectorStore] ===== TWO-LEVEL SEARCH =====")
        print(f"[VectorStore] Query: {query}")
        print(f"[VectorStore] Top-K tables: {top_k_tables}, Top-K columns: {top_k_columns}")

        # Step 1: Search for relevant tables
        print(f"\n[VectorStore] Step 1: Searching for relevant tables...")
        relevant_tables = self.search_tables(session_id, query, top_k_tables)

        if not relevant_tables:
            print(f"[VectorStore] No tables found")
            return {
                "tables": [],
                "columns": [],
                "tables_searched": 0,
                "columns_searched": 0
            }

        # Extract table names
        table_names = [t["table_name"] for t in relevant_tables]
        print(f"[VectorStore] Found {len(relevant_tables)} relevant tables: {table_names}")
        for t in relevant_tables:
            print(f"  - {t['table_name']}: score={t['relevance_score']}")

        # Step 2: Search for relevant columns in those tables
        print(f"\n[VectorStore] Step 2: Searching for relevant columns in those tables...")
        relevant_columns = self.search_columns(session_id, query, table_names, top_k_columns)
        print(f"[VectorStore] Found {len(relevant_columns)} relevant columns:")
        for c in relevant_columns[:5]:  # Show top 5
            print(f"  - {c['full_column_name']}: {c['data_type']}, score={c['relevance_score']}")
        if len(relevant_columns) > 5:
            print(f"  ... and {len(relevant_columns) - 5} more")

        return {
            "tables": relevant_tables,
            "columns": relevant_columns,
            "tables_searched": len(relevant_tables),
            "columns_searched": len(relevant_columns)
        }

    # ==================== RE-EMBED OPERATIONS ====================

    def update_table_embedding(
        self,
        session_id: str,
        table_info: Dict,
        schema: Dict
    ) -> bool:
        """
        Re-embed table after description update.

        Args:
            session_id: The session identifier
            table_info: Updated table metadata
            schema: Table schema

        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"\n[VectorStore] Re-embedding table: {table_info['table_name']}")
            collection = self.client.get_collection(f"tables_{session_id}")

            # Delete old embedding
            old_id = f"{session_id}_{table_info['table_name']}"
            try:
                collection.delete(ids=[old_id])
                print(f"[VectorStore] Deleted old table embedding")
            except:
                pass

            # Create new description with empty sample_data (we don't have it during update)
            doc_text = self._create_table_description(table_info, schema, {})
            print(f"[VectorStore] New table description created ({len(doc_text)} chars)")

            # Get embedding
            embedding = self.embedding_service.get_embedding(doc_text)

            record_count = table_info.get("record_count") or 0

            # Add new embedding
            collection.add(
                documents=[doc_text],
                embeddings=[embedding],
                ids=[old_id],
                metadatas=[{
                    "session_id": session_id,
                    "table_id": table_info["table_id"],
                    "table_name": table_info["table_name"],
                    "mongo_collection": table_info["mongo_collection"],
                    "record_count": int(record_count),
                    "column_count": len(schema)
                }]
            )
            print(f"[VectorStore] Table re-embedded successfully")
            return True

        except Exception as e:
            print(f"[VectorStore] ERROR re-embedding table: {e}")
            import traceback
            traceback.print_exc()
            return False

    def update_column_embedding(
        self,
        session_id: str,
        table_info: Dict,
        column_name: str,
        col_info: Dict
    ) -> bool:
        """
        Re-embed a single column after description update.

        Args:
            session_id: The session identifier
            table_info: Table metadata
            column_name: Name of the column to update
            col_info: Updated column info from schema

        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"\n[VectorStore] Re-embedding column: {table_info['table_name']}.{column_name}")
            collection = self.client.get_collection(f"columns_{session_id}")

            # Delete old embedding
            old_id = f"{session_id}_{table_info['table_name']}_{column_name}"
            try:
                collection.delete(ids=[old_id])
                print(f"[VectorStore] Deleted old column embedding")
            except:
                pass

            # Create new description
            doc_text = self._create_column_description(
                table_info["table_name"],
                column_name,
                col_info,
                []  # No sample data during update
            )

            # Get embedding
            embedding = self.embedding_service.get_embedding(doc_text)

            # Prepare metadata
            data_type = col_info.get("type") or "string"
            format_val = col_info.get("format") or ""
            nullable_val = col_info.get("nullable")
            nullable_str = "true" if nullable_val is True or nullable_val is None else "false"
            description = col_info.get("description") or ""

            # Add new embedding
            collection.add(
                documents=[doc_text],
                embeddings=[embedding],
                ids=[old_id],
                metadatas=[{
                    "session_id": session_id,
                    "table_id": table_info["table_id"],
                    "table_name": table_info["table_name"],
                    "column_name": column_name,
                    "full_column_name": f"{table_info['table_name']}.{column_name}",
                    "data_type": data_type,
                    "format": format_val,
                    "nullable": nullable_str,
                    "description": description
                }]
            )
            print(f"[VectorStore] Column re-embedded successfully")
            return True

        except Exception as e:
            print(f"[VectorStore] ERROR re-embedding column: {e}")
            import traceback
            traceback.print_exc()
            return False

    # ==================== CLEANUP OPERATIONS ====================

    def delete_table_embedding(self, session_id: str, table_name: str) -> bool:
        """
        Remove a table and its columns from both collections.

        Args:
            session_id: The session identifier
            table_name: Name of the table to remove

        Returns:
            True if successful, False otherwise
        """
        try:
            # Remove from tables collection
            tables_collection = self.client.get_collection(f"tables_{session_id}")
            tables_collection.delete(ids=[f"{session_id}_{table_name}"])

            # Remove all columns for this table from columns collection
            columns_collection = self.client.get_collection(f"columns_{session_id}")

            # Get all column IDs for this table
            results = columns_collection.get(
                where={"table_name": table_name}
            )

            if results["ids"]:
                columns_collection.delete(ids=results["ids"])

            return True

        except Exception as e:
            print(f"Error deleting table embedding: {e}")
            return False

    def get_collection_stats(self, session_id: str) -> Dict:
        """Get statistics about the collections."""
        try:
            tables_collection = self.client.get_collection(f"tables_{session_id}")
            columns_collection = self.client.get_collection(f"columns_{session_id}")

            return {
                "total_tables": tables_collection.count(),
                "total_columns": columns_collection.count()
            }
        except Exception as e:
            print(f"Error getting collection stats: {e}")
            return {"total_tables": 0, "total_columns": 0}


# Create singleton vector store instance
vector_store = VectorStore()
