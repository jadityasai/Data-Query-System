"""
LLM Service module for schema inference and query generation.
Supports multiple LLM providers: Gemini (default), OpenAI, and Claude.
"""

import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
import openai
from google import genai
import anthropic

from .config import config
from .vector_store import vector_store


class LLMService:
    """Service for interacting with multiple LLM providers."""

    def __init__(self):
        """Initialize LLM clients."""
        # Initialize OpenAI (for embeddings only)
        if config.OPENAI_API_KEY:
            self.openai_client = openai.OpenAI(api_key=config.OPENAI_API_KEY)

        # Initialize Gemini (default LLM)
        if config.GOOGLE_API_KEY:
            self.gemini_client = genai.Client(api_key=config.GOOGLE_API_KEY)

        # Initialize Claude
        if config.ANTHROPIC_API_KEY:
            self.anthropic_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # ==================== SCHEMA INFERENCE ====================

    def infer_schema(self, columns_with_samples: Dict[str, List], llm_provider: str = "gemini") -> Dict:
        """
        Infer data types from column names and sample values using LLM.

        Args:
            columns_with_samples: Dict mapping column names to sample values
            llm_provider: Which LLM to use (openai, gemini, claude)

        Returns:
            Schema dict with column types and metadata
        """
        print(f"\n[LLMService] Inferring schema using {llm_provider.upper()}")
        print(f"[LLMService] Columns to analyze: {list(columns_with_samples.keys())}")

        prompt = self._build_schema_inference_prompt(columns_with_samples)

        try:
            print(f"[LLMService] Calling {llm_provider} API...")
            if llm_provider == "gemini":
                response = self._call_gemini(prompt)
            elif llm_provider == "openai":
                response = self._call_openai(prompt)
            elif llm_provider == "claude":
                response = self._call_claude(prompt)
            else:
                response = self._call_gemini(prompt)  # Default to Gemini

            print(f"[LLMService] LLM response received ({len(response)} chars)")
            # Parse JSON response
            result = self._parse_json_response(response)

            # Return both schema and table_description
            if "schema" in result:
                print(f"[LLMService] Schema parsed successfully with {len(result['schema'])} columns")
                return {
                    "schema": result["schema"],
                    "table_description": result.get("table_description", "Data table")
                }
            print(f"[LLMService] Schema parsed (legacy format)")
            return {"schema": result, "table_description": "Data table"}

        except Exception as e:
            print(f"[LLMService] ERROR inferring schema: {e}")
            print(f"[LLMService] Using fallback schema")
            # Return basic schema on error
            return self._fallback_schema(columns_with_samples)

    def _build_schema_inference_prompt(self, columns_with_samples: Dict[str, List]) -> str:
        """Build the prompt for schema inference."""
        columns_str = ""
        for col, samples in columns_with_samples.items():
            samples_str = ", ".join(str(s) for s in samples[:5] if s is not None)
            columns_str += f"\n- {col}: [{samples_str}]"

        return f"""Analyze these column names and sample values for the given data where it will be stored in MongoDB.
Return the appropriate data type and a brief description for each column.
Also provide an overall table description based on the data.

Columns and Sample Values:{columns_str}

Return ONLY valid JSON in this exact format for MongoDB:
{{
  "table_description": "A brief description of what this table contains based on the columns and data",
  "schema": {{
    "column_name": {{
      "type": "string|integer|float|datetime|boolean",
      "format": "optional format hint (date, currency, percentage, etc..)",
      "nullable": true|false,
      "description": "Brief description of what this column represents"
    }}
  }}
}}

Rules:
- Use "datetime" for date/timestamp columns.
- Use "float" for currency/cost/price columns.
- Use "integer" for whole numbers (IDs, counts).
- Use "string" for text fields.
- Set nullable: true if samples contain empty/null values.
- Provide meaningful descriptions that explain the purpose of each column clealry.
- Table description should summarize the overall purpose/content of the data clearly.
"""

    def _fallback_schema(self, columns_with_samples: Dict[str, List]) -> Dict:
        """Generate a basic schema when LLM fails."""
        schema = {}
        for col, samples in columns_with_samples.items():
            # Simple type detection
            col_lower = col.lower()

            if any(word in col_lower for word in ["date", "time", "created", "updated"]):
                schema[col] = {"type": "datetime", "format": "date", "nullable": True, "description": f"Date/time field: {col}"}
            elif any(word in col_lower for word in ["cost", "price", "amount", "total", "fee"]):
                schema[col] = {"type": "float", "format": "currency", "nullable": True, "description": f"Monetary value: {col}"}
            elif any(word in col_lower for word in ["count", "quantity", "qty", "num"]):
                schema[col] = {"type": "integer", "nullable": True, "description": f"Numeric count: {col}"}
            else:
                schema[col] = {"type": "string", "nullable": True, "description": f"Text field: {col}"}

        return {"schema": schema, "table_description": "Data table with various fields"}

    # ==================== QUERY GENERATION ====================

    def generate_query(
        self,
        session_id: str,
        user_query: str,
        llm_provider: str = "gemini"
    ) -> Dict:
        """
        Generate MongoDB query from natural language using two-level retrieval.

        Args:
            session_id: The session identifier
            user_query: Natural language query from user
            llm_provider: Which LLM to use

        Returns:
            Dict with generated query and metadata
        """
        try:
            print(f"\n[LLMService] ===== GENERATING QUERY =====")
            print(f"[LLMService] User query: {user_query}")
            print(f"[LLMService] LLM Provider: {llm_provider}")

            # Step 1: Two-level search in ChromaDB
            print(f"\n[LLMService] Step 1: Two-level semantic search in ChromaDB")
            retrieval_results = vector_store.two_level_search(
                session_id=session_id,
                query=user_query
            )

            if not retrieval_results["tables"]:
                print(f"[LLMService] ERROR: No tables found in session")
                return {
                    "success": False,
                    "error": "No tables found in session"
                }

            if not retrieval_results["columns"]:
                print(f"[LLMService] ERROR: No relevant columns found")
                return {
                    "success": False,
                    "error": "No relevant columns found"
                }

            print(f"[LLMService] Found {retrieval_results['tables_searched']} tables, {retrieval_results['columns_searched']} columns")

            # Step 2: Retrieve possible values for the selected columns
            print(f"\n[LLMService] Step 2: Retrieving possible values for columns")
            column_names = [col["full_column_name"] for col in retrieval_results["columns"]]
            column_values = vector_store.get_values_for_columns(session_id, column_names)

            # Step 3: Build context for LLM
            print(f"\n[LLMService] Step 3: Building context for LLM")
            tables_context = self._build_tables_context(retrieval_results["tables"])
            columns_context = self._build_columns_context(retrieval_results["columns"])
            values_context = self._build_values_context(column_values)
            print(f"[LLMService] Tables context:\n{tables_context}")
            print(f"[LLMService] Columns context:\n{columns_context}")
            print(f"[LLMService] Values context:\n{values_context}")

            # Step 4: Generate query using LLM
            print(f"\n[LLMService] Step 4: Calling {llm_provider} to generate MongoDB query")
            prompt = self._build_query_generation_prompt(
                tables_context=tables_context,
                columns_context=columns_context,
                values_context=values_context,
                user_query=user_query
            )

            if llm_provider == "gemini":
                response = self._call_gemini(prompt)
            elif llm_provider == "openai":
                response = self._call_openai(prompt)
            elif llm_provider == "claude":
                response = self._call_claude(prompt)
            else:
                response = self._call_gemini(prompt)  # Default to Gemini

            print(f"[LLMService] LLM response received ({len(response)} chars)")

            # Parse the response
            query_info = self._parse_json_response(response)
            print(f"[LLMService] Generated query: {query_info}")

            return {
                "success": True,
                "relevant_tables": retrieval_results["tables"],
                "relevant_columns": retrieval_results["columns"],
                "tables_searched": retrieval_results["tables_searched"],
                "columns_searched": retrieval_results["columns_searched"],
                "generated_query": query_info
            }

        except Exception as e:
            print(f"[LLMService] ERROR generating query: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e)
            }

    def _build_tables_context(self, tables: List[Dict]) -> str:
        """Build tables context string for LLM prompt."""
        lines = ["Available Tables:"]
        for t in tables:
            lines.append(
                f"  - {t['table_name']} "
                f"(MongoDB collection: {t['mongo_collection']}, "
                f"{t.get('record_count', 0)} records, "
                f"relevance: {t.get('relevance_score', 0)})"
            )
        return "\n".join(lines)

    def _build_columns_context(self, columns: List[Dict]) -> str:
        """Build columns context string for LLM prompt."""
        # Group columns by table
        by_table = {}
        for col in columns:
            table = col["table_name"]
            if table not in by_table:
                by_table[table] = []
            by_table[table].append(col)

        lines = ["Relevant Columns:"]
        for table, cols in by_table.items():
            lines.append(f"\n  Table: {table}")
            for col in cols:
                format_str = f" ({col['format']})" if col.get('format') else ""
                lines.append(
                    f"    - {col['column_name']}: {col['data_type']}{format_str} "
                    f"[relevance: {col.get('relevance_score', 0)}]"
                )

        return "\n".join(lines)

    def _build_values_context(self, column_values: Dict[str, List[str]]) -> str:
        """Build values context string for LLM prompt."""
        if not column_values:
            return "No sample values available."

        lines = ["Possible Values for Columns:"]
        for col_name, values in column_values.items():
            if values:
                # Take top 5 values
                top_values = values[:5]
                values_str = ", ".join(f'"{v}"' for v in top_values)
                lines.append(f"  - {col_name}: [{values_str}]")

        return "\n".join(lines)

    def _build_query_generation_prompt(
        self,
        tables_context: str,
        columns_context: str,
        values_context: str,
        user_query: str
    ) -> str:
        """Build the prompt for MongoDB query generation."""
        current_date = datetime.now().strftime("%Y-%m-%d")
        current_month_start = datetime.now().replace(day=1).strftime("%Y-%m-%d")
        current_month_end = datetime.now().strftime("%Y-%m-%d")

        return f"""You are an Expert Senior MongoDB Query Writer with 10 years of experience.
Generate a MongoDB query for the given User Query.

User Query: {user_query}
Relevant Tables: {tables_context}
Relevant Columns: {columns_context}
Possible values: {values_context}
Today's date: {current_date}
Current month start: {current_month_start}

Instructions:
1. Identify the most appropriate table from 'Relevant Tables' based on the query.
2. Use ONLY the exact column names from 'Relevant Columns'.
3. Use 'Possible Values' to understand what values exist in each column.
4. Generate a valid MongoDB query or aggregation pipeline.

CRITICAL DATE RULES:
- For ALL datetime/date fields, use ISO 8601 format: "YYYY-MM-DDTHH:MM:SSZ"
- Example: "2025-12-01T00:00:00Z" (NOT datetime(...) wrapper)
- "this month" means from "{current_month_start}T00:00:00Z" to "{current_date}T23:59:59Z"
- "last 7 days" means from 7 days ago to today
- Always use $gte and $lte for date ranges

Example date query in aggregation:
{{
    "$match": {{
        "Ship Date": {{
            "$gte": "2025-12-01T00:00:00Z",
            "$lte": "2025-12-31T23:59:59Z"
        }}
    }}
}}

Example date query in find:
{{
    "Ship Date": {{
        "$gte": "2025-12-01T00:00:00Z",
        "$lte": "2025-12-31T23:59:59Z"
    }}
}}

Return ONLY valid JSON:
{{
    "table": "<table_name>",
    "mongo_collection": "<collection_name from Available Tables>",
    "type": "find|aggregate|count",
    "query": <MongoDB query object or aggregation pipeline array>,
    "projection": <optional: fields to return for find queries>,
    "explanation": "<brief explanation of what the query does>"
}}
"""

    # ==================== LLM PROVIDER METHODS ====================

    def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API."""
        response = self.openai_client.chat.completions.create(
            model="gpt-4.1",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that generates JSON responses."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=2000
        )
        return response.choices[0].message.content

    def _call_gemini(self, prompt: str) -> str:
        """Call Google Gemini API using new genai client."""
        response = self.gemini_client.models.generate_content(
            model="gemini-3-pro-preview", #gemini-2.0-flash-001",
            contents=prompt
        )
        return response.text

    def _call_claude(self, prompt: str) -> str:
        """Call Anthropic Claude API."""
        response = self.anthropic_client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=2000,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text

    # ==================== UTILITY METHODS ====================

    def _parse_json_response(self, response: str) -> Dict:
        """Parse JSON from LLM response, handling markdown code blocks."""
        # Remove markdown code blocks if present
        response = response.strip()

        # Handle ```json ... ``` format
        if response.startswith("```"):
            # Find the end of the code block
            lines = response.split("\n")
            json_lines = []
            in_block = False

            for line in lines:
                if line.startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.startswith("```") and in_block:
                    break
                elif in_block:
                    json_lines.append(line)

            response = "\n".join(json_lines)

        # Try to find JSON object in response
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass

        # Return empty dict if parsing fails
        print(f"Failed to parse JSON response: {response[:200]}...")
        return {}

    def get_available_providers(self) -> List[str]:
        """Get list of available LLM providers based on configured API keys."""
        return config.get_available_llm_providers()


# Create singleton LLM service instance
llm_service = LLMService()
