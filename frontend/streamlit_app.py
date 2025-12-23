"""
Streamlit Frontend for the Table NL Data Query System.
Provides a user-friendly interface for uploading data and querying with natural language.
"""

import streamlit as st
import requests
import pandas as pd
import json
from typing import Dict, List, Optional
from datetime import datetime

# API Configuration
API_BASE_URL = "http://127.0.0.1:5000/api"


# ==================== API CLIENT FUNCTIONS ====================

def api_request(method: str, endpoint: str, **kwargs) -> Dict:
    """Make API request and handle errors."""
    url = f"{API_BASE_URL}{endpoint}"
    try:
        response = requests.request(method, url, **kwargs)
        return response.json()
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "Cannot connect to API server. Make sure the backend is running."}
    except Exception as e:
        return {"success": False, "error": str(e)}


def list_all_sessions() -> Dict:
    """List all available sessions."""
    return api_request("GET", "/sessions")


def create_session(name: str = None) -> Dict:
    """Create a new session."""
    json_data = {"name": name} if name else None
    return api_request("POST", "/session", json=json_data)


def get_session(session_id: str) -> Dict:
    """Get session information."""
    return api_request("GET", "/session", params={"session_id": session_id})


def delete_session(session_id: str) -> Dict:
    """Delete a session."""
    return api_request("DELETE", "/session", params={"session_id": session_id})


def rename_session(session_id: str, name: str) -> Dict:
    """Rename a session."""
    return api_request("PUT", "/session/rename", json={"session_id": session_id, "name": name})


def clear_all_data() -> Dict:
    """Clear all data: sessions, MongoDB, ChromaDB, and uploaded files."""
    return api_request("DELETE", "/admin/clear-all")


def upload_file(session_id: str, file, table_name: str, llm_provider: str) -> Dict:
    """Upload an Excel file."""
    files = {"file": (file.name, file.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    data = {
        "session_id": session_id,
        "table_name": table_name,
        "llm_provider": llm_provider
    }
    return api_request("POST", "/upload", files=files, data=data)


def get_tables(session_id: str) -> Dict:
    """Get all tables in a session."""
    return api_request("GET", "/tables", params={"session_id": session_id})


def delete_table(session_id: str, table_id: str) -> Dict:
    """Delete a table."""
    return api_request("DELETE", f"/tables/{table_id}", params={"session_id": session_id})


def get_schema(session_id: str, table_id: str) -> Dict:
    """Get table schema."""
    return api_request("GET", f"/schema/{table_id}", params={"session_id": session_id})


def update_table_description(session_id: str, table_id: str, description: str) -> Dict:
    """Update table description."""
    return api_request("PUT", f"/tables/{table_id}/description", json={
        "session_id": session_id,
        "description": description
    })


def update_column_description(session_id: str, table_id: str, column_name: str, description: str) -> Dict:
    """Update column description."""
    return api_request("PUT", f"/tables/{table_id}/column/{column_name}/description", json={
        "session_id": session_id,
        "description": description
    })


def execute_query(session_id: str, query: str, llm_provider: str) -> Dict:
    """Execute a natural language query."""
    return api_request("POST", "/query", json={
        "session_id": session_id,
        "query": query,
        "llm_provider": llm_provider
    })


def get_providers() -> List[str]:
    """Get available LLM providers."""
    result = api_request("GET", "/providers")
    if result.get("success"):
        return result.get("providers", ["gemini"])
    return ["gemini"]  # Default to Gemini


# ==================== HELPER FUNCTIONS ====================

def format_datetime(dt_str: str) -> str:
    """Format datetime string for display."""
    if not dt_str:
        return "N/A"
    try:
        dt = datetime.fromisoformat(dt_str)
        return dt.strftime("%Y-%m-%d %H:%M")
    except:
        return dt_str


# ==================== UI COMPONENTS ====================

def render_header():
    """Render the application header."""
    st.set_page_config(
        page_title="Data Query System",
        page_icon="📊",
        layout="wide"
    )

    st.title("📊 Data Query System")
    st.markdown("Upload Excel files and query your data using natural language")
    st.divider()


def render_session_manager():
    """Render session management section in sidebar."""
    st.sidebar.header("📁 Session Management")

    # Initialize session state
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "session_name" not in st.session_state:
        st.session_state.session_name = None

    # Load existing sessions
    sessions_result = list_all_sessions()
    existing_sessions = sessions_result.get("sessions", []) if sessions_result.get("success") else []

    # Session selection mode
    st.sidebar.subheader("Choose Session")

    # Option to select existing session or create new
    session_options = ["➕ Create New Session"]
    session_map = {}

    for sess in existing_sessions:
        label = f"📂 {sess['name']} ({sess['tables_count']} tables)"
        session_options.append(label)
        session_map[label] = sess

    selected_option = st.sidebar.selectbox(
        "Select Session",
        options=session_options,
        index=0 if not st.session_state.session_id else next(
            (i for i, opt in enumerate(session_options)
             if opt in session_map and session_map[opt]["id"] == st.session_state.session_id),
            0
        ),
        key="session_selector"
    )

    # Handle session selection
    if selected_option == "➕ Create New Session":
        # Show create session form
        with st.sidebar.expander("Create New Session", expanded=not st.session_state.session_id):
            new_session_name = st.text_input(
                "Session Name",
                placeholder="My Data Analysis",
                key="new_session_name"
            )
            if st.button("🆕 Create Session", use_container_width=True, type="primary"):
                result = create_session(name=new_session_name if new_session_name else None)
                if result.get("success"):
                    st.session_state.session_id = result["session"]["id"]
                    st.session_state.session_name = result["session"]["name"]
                    st.rerun()
                else:
                    st.sidebar.error(result.get("error", "Failed to create session"))
    else:
        # Load selected session
        selected_session = session_map.get(selected_option)
        if selected_session and selected_session["id"] != st.session_state.session_id:
            st.session_state.session_id = selected_session["id"]
            st.session_state.session_name = selected_session["name"]
            st.rerun()

    st.sidebar.divider()

    # Display current session info
    if st.session_state.session_id:
        st.sidebar.subheader("Current Session")
        st.sidebar.success(f"**{st.session_state.session_name or st.session_state.session_id}**")
        st.sidebar.caption(f"ID: `{st.session_state.session_id}`")

        # Get session stats
        session_info = get_session(st.session_state.session_id)
        if session_info.get("success"):
            session = session_info["session"]
            col1, col2 = st.sidebar.columns(2)
            col1.metric("Tables", session.get("tables_count", 0))
            col2.metric("Records", session.get("total_records", 0))

            # Show timestamps
            st.sidebar.caption(f"Created: {format_datetime(session.get('created_at'))}")
            st.sidebar.caption(f"Updated: {format_datetime(session.get('updated_at'))}")

        st.sidebar.divider()

        # Session actions
        st.sidebar.subheader("Session Actions")

        # Rename session
        with st.sidebar.expander("✏️ Rename Session"):
            new_name = st.text_input("New Name", value=st.session_state.session_name or "", key="rename_input")
            if st.button("Save", key="rename_btn"):
                if new_name:
                    result = rename_session(st.session_state.session_id, new_name)
                    if result.get("success"):
                        st.session_state.session_name = new_name
                        st.rerun()
                    else:
                        st.error("Failed to rename")

        # Delete session button
        if st.sidebar.button("🗑️ Delete Session", use_container_width=True, type="secondary"):
            result = delete_session(st.session_state.session_id)
            if result.get("success"):
                st.session_state.session_id = None
                st.session_state.session_name = None
                st.rerun()
            else:
                st.sidebar.error(result.get("error", "Failed to delete session"))

    else:
        st.sidebar.info("Select a session or create a new one to start")

    # Show all sessions in an expander
    if existing_sessions:
        st.sidebar.divider()
        with st.sidebar.expander(f"📋 All Sessions ({len(existing_sessions)})"):
            for sess in existing_sessions:
                is_current = sess["id"] == st.session_state.session_id
                prefix = "✅ " if is_current else "   "
                st.markdown(f"{prefix}**{sess['name']}**")
                st.caption(f"   {sess['tables_count']} tables | {sess['total_records']} records")
                st.caption(f"   Updated: {format_datetime(sess.get('updated_at'))}")
                st.markdown("---")

    # Admin section - Clear all data
    st.sidebar.divider()
    st.sidebar.subheader("⚠️ Admin")
    with st.sidebar.expander("Danger Zone", expanded=False):
        st.warning("This will permanently delete ALL data!")
        st.caption("• All sessions\n• All MongoDB collections\n• All ChromaDB embeddings\n• All uploaded files")

        # Confirmation checkbox
        confirm = st.checkbox("I understand this cannot be undone", key="clear_confirm")

        if st.button("🗑️ Clear All Data", type="primary", disabled=not confirm, use_container_width=True):
            with st.spinner("Clearing all data..."):
                result = clear_all_data()

            if result.get("success"):
                st.success("All data cleared successfully!")
                details = result.get("details", {})
                st.caption(f"Sessions: {details.get('sessions_deleted', 0)}")
                st.caption(f"MongoDB: {details.get('mongo_collections_deleted', 0)}")
                st.caption(f"ChromaDB: {details.get('chroma_collections_deleted', 0)}")

                # Reset session state
                st.session_state.session_id = None
                st.session_state.session_name = None
                st.rerun()
            else:
                st.error(result.get("error", "Failed to clear data"))


def render_file_upload():
    """Render file upload section."""
    st.header("📁 Upload Excel File")

    if not st.session_state.session_id:
        st.warning("Please create or select a session first using the sidebar.")
        return

    col1, col2 = st.columns([2, 1])

    with col1:
        uploaded_file = st.file_uploader(
            "Choose an Excel file",
            type=["xlsx"],
            help="Upload an Excel (.xlsx) file to analyze"
        )

    with col2:
        table_name = st.text_input(
            "Table Name (optional)",
            placeholder="Auto-generated from filename",
            help="Custom name for this table"
        )

        # Get available providers
        providers = get_providers()
        llm_provider = st.selectbox(
            "LLM Provider for Schema Inference",
            options=providers,
            index=0,
            help="Select which LLM to use for inferring data types"
        )

    if uploaded_file:
        if st.button("📤 Upload & Process", type="primary", use_container_width=True):
            with st.spinner("Processing file... This may take a moment."):
                result = upload_file(
                    st.session_state.session_id,
                    uploaded_file,
                    table_name,
                    llm_provider
                )

                if result.get("success"):
                    st.success(result.get("message", "File uploaded successfully!"))
                    st.rerun()
                else:
                    st.error(result.get("error", "Upload failed"))


def render_tables_list():
    """Render list of uploaded tables."""
    st.header("📋 Uploaded Tables")

    if not st.session_state.session_id:
        st.warning("Please create or select a session first.")
        return

    result = get_tables(st.session_state.session_id)

    if not result.get("success"):
        st.error(result.get("error", "Failed to load tables"))
        return

    tables = result.get("tables", [])

    if not tables:
        st.info("No tables uploaded yet. Upload an Excel file to get started.")
        return

    # Display table summary
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Tables", result.get("total_tables", 0))
    col2.metric("Total Records", result.get("total_records", 0))
    col3.metric("Total Columns", result.get("total_columns", 0))

    st.divider()

    # Display tables
    for table in tables:
        with st.expander(
            f"{'✅' if table.get('is_active') else '⬜'} **{table['table_name']}** - {table['record_count']} rows, {table['column_count']} columns",
            expanded=table.get('is_active', False)
        ):
            # Display table description with edit option
            table_desc = table.get("table_description", "Data table")

            desc_col1, desc_col2 = st.columns([5, 1])
            with desc_col1:
                st.info(f"📝 **Table Description:** {table_desc}")
            with desc_col2:
                if st.button("✏️ Edit", key=f"edit_table_desc_{table['table_id']}"):
                    st.session_state[f"editing_table_desc_{table['table_id']}"] = True

            # Show edit form for table description
            if st.session_state.get(f"editing_table_desc_{table['table_id']}", False):
                with st.form(key=f"table_desc_form_{table['table_id']}"):
                    new_table_desc = st.text_area(
                        "Edit Table Description",
                        value=table_desc,
                        key=f"new_table_desc_{table['table_id']}"
                    )
                    form_col1, form_col2 = st.columns(2)
                    with form_col1:
                        if st.form_submit_button("💾 Save", type="primary"):
                            result = update_table_description(
                                st.session_state.session_id,
                                table["table_id"],
                                new_table_desc
                            )
                            if result.get("success"):
                                st.success("Table description updated!")
                                st.session_state[f"editing_table_desc_{table['table_id']}"] = False
                                st.rerun()
                            else:
                                st.error(result.get("error", "Failed to update"))
                    with form_col2:
                        if st.form_submit_button("Cancel"):
                            st.session_state[f"editing_table_desc_{table['table_id']}"] = False
                            st.rerun()

            col1, col2, col3 = st.columns([2, 1, 1])

            with col1:
                # Show schema
                schema_result = get_schema(st.session_state.session_id, table["table_id"])
                if schema_result.get("success"):
                    schema = schema_result.get("schema", {})
                    st.markdown("**Column Schema:**")
                    schema_df = pd.DataFrame([
                        {
                            "Column": col,
                            "Type": info.get("type", "string"),
                            "Format": info.get("format", "-"),
                            "Description": info.get("description", "-")
                        }
                        for col, info in schema.items()
                    ])
                    st.dataframe(schema_df, use_container_width=True, hide_index=True)

                    # Edit column descriptions
                    with st.expander("✏️ Edit Column Descriptions"):
                        for col_name, col_info in schema.items():
                            col_desc = col_info.get("description", "")
                            edit_key = f"col_desc_{table['table_id']}_{col_name}"

                            st.markdown(f"**{col_name}** ({col_info.get('type', 'string')})")
                            new_desc = st.text_input(
                                "Description",
                                value=col_desc,
                                key=edit_key,
                                label_visibility="collapsed"
                            )

                            if new_desc != col_desc:
                                if st.button("💾 Save", key=f"save_{edit_key}"):
                                    result = update_column_description(
                                        st.session_state.session_id,
                                        table["table_id"],
                                        col_name,
                                        new_desc
                                    )
                                    if result.get("success"):
                                        st.success(f"Updated '{col_name}' description!")
                                        st.rerun()
                                    else:
                                        st.error(result.get("error", "Failed to update"))
                            st.divider()

            with col3:
                if st.button("🗑️ Delete", key=f"del_{table['table_id']}"):
                    delete_result = delete_table(st.session_state.session_id, table["table_id"])
                    if delete_result.get("success"):
                        st.rerun()
                    else:
                        st.error("Failed to delete table")


def render_query_interface():
    """Render the query interface."""
    st.header("🔍 Query Your Data")

    if not st.session_state.session_id:
        st.warning("Please create or select a session first.")
        return

    # Check if there are tables
    tables_result = get_tables(st.session_state.session_id)
    if not tables_result.get("success") or not tables_result.get("tables"):
        st.info("Upload some data first to start querying.")
        return

    # Provider selection
    providers = get_providers()
    llm_provider = st.selectbox(
        "🤖 LLM Provider",
        options=providers,
        index=0,
        help="Select which LLM to use for query generation",
        key="query_provider"
    )

    # Query input
    query = st.text_area(
        "💬 Enter your question",
        placeholder="Example: How many shipments were created this month?",
        help="Ask questions about your data in plain English",
        height=100
    )

    # Sample queries
    with st.expander("📝 Sample Queries"):
        st.markdown("""
        - How many shipments were created this month?
        - Show total shipment cost for the current month
        - Provide a cost analysis of shipments grouped by status
        - List the top 5 most expensive shipments
        - Show shipments created in the last 7 days
        """)

    if st.button("🔍 Execute Query", type="primary", use_container_width=True):
        if not query.strip():
            st.warning("Please enter a query")
            return

        with st.spinner("Analyzing query and searching data..."):
            result = execute_query(st.session_state.session_id, query, llm_provider)

        if result.get("success"):
            render_query_results(result)
        else:
            st.error(result.get("error", "Query failed"))
            if "generated_query" in result:
                with st.expander("🔧 Debug: Generated Query"):
                    st.json(result["generated_query"])


def render_query_results(result: Dict):
    """Render query results."""
    st.divider()
    st.subheader("📊 Results")

    # Retrieval info
    retrieval = result.get("retrieval", {})

    with st.expander("🎯 Retrieval Details", expanded=False):
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**Relevant Tables:**")
            for table in retrieval.get("relevant_tables", []):
                st.markdown(f"- {table['table_name']} (score: {table.get('relevance_score', 0):.2f})")

        with col2:
            st.markdown("**Relevant Columns:**")
            for col in retrieval.get("relevant_columns", [])[:10]:
                st.markdown(f"- {col['full_column_name']} ({col.get('relevance_score', 0):.2f})")

    # Generated query
    with st.expander("🔧 Generated MongoDB Query", expanded=False):
        generated = result.get("generated_query", {})
        st.markdown(f"**Table:** {generated.get('table', 'N/A')}")
        st.markdown(f"**Type:** {generated.get('type', 'N/A')}")
        st.markdown(f"**Explanation:** {generated.get('explanation', 'N/A')}")
        st.code(json.dumps(generated.get("query", {}), indent=2), language="json")

    # Results
    results = result.get("results", [])
    result_count = result.get("result_count", 0)

    st.markdown(f"**Found {result_count} result(s)**")

    if results:
        # Convert to DataFrame for better display
        df = pd.DataFrame(results)

        # Format datetime columns
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    df[col] = pd.to_datetime(df[col])
                except:
                    pass

        st.dataframe(df, use_container_width=True, hide_index=True)

        # Download button
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download Results (CSV)",
            data=csv,
            file_name="query_results.csv",
            mime="text/csv"
        )
    else:
        st.info("No results found for your query.")


# ==================== MAIN APP ====================

def main():
    """Main application entry point."""
    render_header()
    render_session_manager()

    # All sections on single page
    render_file_upload()

    st.divider()
    render_tables_list()

    st.divider()
    render_query_interface()

    # Footer
    st.divider()
    st.markdown(
        """
        <div style='text-align: center; color: gray;'>
            Natural Language Data Query System | Powered by LLMs
        </div>
        """,
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()
