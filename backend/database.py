"""
Database module for MongoDB operations.
Handles connection, CRUD operations, and query execution.
"""

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, OperationFailure
from datetime import datetime
from typing import Optional, Dict, List, Any
from bson import ObjectId
import re
import certifi
from dateutil import parser as date_parser

from .config import config


class Database:
    """MongoDB database handler class."""

    _instance = None
    _client = None
    _db = None
    _connected = False

    def __new__(cls):
        """Singleton pattern to ensure single database connection."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize database - connection is lazy."""
        pass

    def connect(self):
        """Establish connection to MongoDB Atlas."""
        if self._connected:
            return True

        try:
            # Connect to MongoDB Atlas with proper SSL/TLS settings
            self._client = MongoClient(
                config.MONGODB_URI,
                serverSelectionTimeoutMS=10000,
                tls=True,
                tlsCAFile=certifi.where()
            )
            self._db = self._client[config.MONGODB_DATABASE]
            # Test connection
            self._client.admin.command('ping')
            self._connected = True
            print(f"Connected to MongoDB Atlas: {config.MONGODB_DATABASE}")
            return True
        except ConnectionFailure as e:
            print(f"Failed to connect to MongoDB Atlas: {e}")
            print("Make sure your IP is whitelisted in MongoDB Atlas Network Access settings.")
            self._connected = False
            raise

    def ensure_connected(self):
        """Ensure database is connected, raise error if not."""
        if not self._connected:
            self.connect()

    @property
    def db(self):
        """Get database instance."""
        self.ensure_connected()
        return self._db

    @property
    def is_connected(self):
        """Check if database is connected."""
        return self._connected

    def create_collection(self, collection_name: str) -> bool:
        """Create a new collection."""
        try:
            self.db.create_collection(collection_name)
            return True
        except OperationFailure:
            # Collection might already exist
            return True

    def drop_collection(self, collection_name: str) -> bool:
        """Drop a collection."""
        try:
            self.db.drop_collection(collection_name)
            return True
        except Exception as e:
            print(f"Error dropping collection {collection_name}: {e}")
            return False

    def insert_documents(self, collection_name: str, documents: List[Dict]) -> int:
        """Insert multiple documents into a collection."""
        try:
            print(f"\n[MongoDB] Inserting {len(documents)} documents into collection: {collection_name}")
            collection = self.db[collection_name]
            result = collection.insert_many(documents)
            print(f"[MongoDB] Successfully inserted {len(result.inserted_ids)} documents")
            return len(result.inserted_ids)
        except Exception as e:
            print(f"[MongoDB] ERROR inserting documents: {e}")
            raise

    def create_index(self, collection_name: str, field: str, ascending: bool = True):
        """Create an index on a field."""
        try:
            collection = self.db[collection_name]
            direction = ASCENDING if ascending else DESCENDING
            collection.create_index([(field, direction)])
        except Exception as e:
            print(f"Error creating index on {field}: {e}")

    def find(
        self,
        collection_name: str,
        query: Dict = None,
        projection: Dict = None,
        sort: List = None,
        limit: int = None
    ) -> List[Dict]:
        """Execute a find query."""
        try:
            collection = self.db[collection_name]
            cursor = collection.find(query or {}, projection or {})

            if sort:
                cursor = cursor.sort(sort)
            if limit:
                cursor = cursor.limit(limit)

            # Convert ObjectId to string for JSON serialization
            results = []
            for doc in cursor:
                if '_id' in doc:
                    doc['_id'] = str(doc['_id'])
                results.append(doc)

            return results
        except Exception as e:
            print(f"Error executing find query: {e}")
            raise

    def aggregate(self, collection_name: str, pipeline: List[Dict]) -> List[Dict]:
        """Execute an aggregation pipeline."""
        try:
            collection = self.db[collection_name]
            cursor = collection.aggregate(pipeline)

            results = []
            for doc in cursor:
                if '_id' in doc and isinstance(doc['_id'], ObjectId):
                    doc['_id'] = str(doc['_id'])
                results.append(doc)

            return results
        except Exception as e:
            print(f"Error executing aggregation: {e}")
            raise

    def count_documents(self, collection_name: str, query: Dict = None) -> int:
        """Count documents matching a query."""
        try:
            collection = self.db[collection_name]
            return collection.count_documents(query or {})
        except Exception as e:
            print(f"Error counting documents: {e}")
            raise

    def _convert_dates_in_query(self, obj: Any) -> Any:
        """
        Recursively convert date strings to datetime objects in a query.
        Handles formats like:
        - "2025-12-01T00:00:00Z"
        - "2025-12-01 00:00:00"
        - "2025-12-01"
        - datetime("2025-12-01T00:00:00Z")
        - ISODate("2025-12-01T00:00:00Z")
        """
        if isinstance(obj, dict):
            converted = {}
            for key, value in obj.items():
                converted[key] = self._convert_dates_in_query(value)
            return converted
        elif isinstance(obj, list):
            return [self._convert_dates_in_query(item) for item in obj]
        elif isinstance(obj, str):
            # Check for datetime(...) or ISODate(...) wrapper
            datetime_match = re.match(r'^(?:datetime|ISODate)\(["\'](.+)["\']\)$', obj.strip())
            if datetime_match:
                date_str = datetime_match.group(1)
                try:
                    return date_parser.parse(date_str)
                except:
                    return obj

            # Check for ISO date formats
            iso_patterns = [
                r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?$',  # ISO 8601 with time
                r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$',  # Space-separated datetime
                r'^\d{4}-\d{2}-\d{2}$',  # Date only
            ]

            for pattern in iso_patterns:
                if re.match(pattern, obj.strip()):
                    try:
                        return date_parser.parse(obj)
                    except:
                        return obj
            return obj
        else:
            return obj

    def execute_query(self, collection_name: str, query_type: str, query: Any, projection: Dict = None) -> List[Dict]:
        """Execute a query based on type (find, aggregate, count)."""
        try:
            print(f"\n[MongoDB] Executing {query_type} query on collection: {collection_name}")
            print(f"[MongoDB] Original Query: {query}")

            # Convert date strings to datetime objects
            query = self._convert_dates_in_query(query)
            print(f"[MongoDB] Converted Query: {query}")

            if projection:
                print(f"[MongoDB] Projection: {projection}")

            if query_type == "find":
                sort = None
                limit = None
                filter_query = query

                # Handle sort and limit in query
                if isinstance(query, dict):
                    if "$sort" in query:
                        sort_spec = query.pop("$sort")
                        sort = [(k, v) for k, v in sort_spec.items()]
                    if "$limit" in query:
                        limit = query.pop("$limit")

                results = self.find(collection_name, filter_query, projection, sort, limit)
                print(f"[MongoDB] Query returned {len(results)} results")
                return results

            elif query_type == "aggregate":
                results = self.aggregate(collection_name, query)
                print(f"[MongoDB] Aggregation returned {len(results)} results")
                return results

            elif query_type == "count":
                count = self.count_documents(collection_name, query)
                print(f"[MongoDB] Count: {count}")
                return [{"count": count}]

            else:
                raise ValueError(f"Unknown query type: {query_type}")

        except Exception as e:
            print(f"[MongoDB] ERROR executing query: {e}")
            raise

    def list_collections(self, prefix: str = None) -> List[str]:
        """List all collections, optionally filtered by prefix."""
        try:
            collections = self.db.list_collection_names()
            if prefix:
                collections = [c for c in collections if c.startswith(prefix)]
            return collections
        except Exception as e:
            print(f"Error listing collections: {e}")
            return []

    def get_collection_stats(self, collection_name: str) -> Dict:
        """Get statistics for a collection."""
        try:
            collection = self.db[collection_name]
            count = collection.count_documents({})
            return {
                "name": collection_name,
                "document_count": count
            }
        except Exception as e:
            print(f"Error getting collection stats: {e}")
            return {}

    def close(self):
        """Close database connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None


# Create singleton database instance
db = Database()
