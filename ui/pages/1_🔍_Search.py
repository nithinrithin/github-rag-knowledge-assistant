"""
Search page for exploring the knowledge base.
"""
import streamlit as st
import requests
import os
from typing import Dict, List

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "300"))  # Default 5 minutes

st.set_page_config(
    page_title="Search - RAG Knowledge Assistant",
    page_icon="🔍",
    layout="wide"
)

# Initialize session state
if "api_key" not in st.session_state:
    st.session_state.api_key = os.getenv("API_KEY", "")


def make_api_request(endpoint: str, method: str = "GET", data: Dict = None) -> Dict:
    """Make a request to the FastAPI backend."""
    headers = {}
    if st.session_state.get("api_key"):
        headers["X-API-Key"] = st.session_state.api_key
    
    url = f"{API_URL}{endpoint}"
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=API_TIMEOUT)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=API_TIMEOUT)
        
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"❌ API Error: {e}")
        return None


# Sidebar
with st.sidebar:
    st.title("🔧 Search Settings")
    
    api_key_input = st.text_input(
        "API Key",
        value=st.session_state.api_key,
        type="password"
    )
    if api_key_input != st.session_state.api_key:
        st.session_state.api_key = api_key_input
    
    top_k = st.slider("Number of results", min_value=1, max_value=50, value=10)
    min_score = st.slider("Minimum score", min_value=0.0, max_value=1.0, value=0.0, step=0.05)
    repo_filter = st.text_input("Filter by repository", placeholder="owner/repo")


# Main content
st.title("🔍 Search Documentation")
st.markdown("Perform semantic search across all indexed repositories")

# Search input
query = st.text_input(
    "Search query",
    placeholder="Enter keywords or a question...",
    help="Search using natural language or keywords"
)

if st.button("🔎 Search", type="primary", use_container_width=True):
    if not query:
        st.warning("Please enter a search query")
        st.stop()
    
    with st.spinner("Searching..."):
        # Prepare request
        request_data = {
            "query": query,
            "top_k": top_k,
            "min_score": min_score
        }
        if repo_filter:
            request_data["repo_filter"] = repo_filter
        
        # Make API call
        response = make_api_request("/api/v1/search", method="POST", data=request_data)
        
        if response:
            results = response.get("results", [])
            
            if not results:
                st.info("No results found. Try adjusting your query or lowering the minimum score.")
            else:
                st.success(f"Found {response['total_results']} results in {response['latency_ms']:.2f}ms")
                
                # Display results
                for i, result in enumerate(results, 1):
                    with st.container():
                        col1, col2 = st.columns([4, 1])
                        
                        with col1:
                            st.markdown(f"### {i}. {result['file']}")
                            st.markdown(f"**Repository:** `{result['repo']}`")
                            st.markdown(f"**URL:** [{result['file']}]({result['url']})")
                        
                        with col2:
                            st.metric("Score", f"{result['score']:.3f}")
                        
                        # Content preview
                        with st.expander("View content"):
                            st.code(result['content'][:1000] + ("..." if len(result['content']) > 1000 else ""))
                        
                        st.divider()
