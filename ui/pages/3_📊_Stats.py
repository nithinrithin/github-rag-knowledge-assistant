"""
Statistics page for system metrics.
"""
import streamlit as st
import requests
import os
from typing import Dict

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "300"))  # Default 5 minutes

st.set_page_config(
    page_title="Statistics - RAG Knowledge Assistant",
    page_icon="📊",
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
    st.title("⚙️ Configuration")
    
    api_key_input = st.text_input(
        "API Key",
        value=st.session_state.api_key,
        type="password"
    )
    if api_key_input != st.session_state.api_key:
        st.session_state.api_key = api_key_input


# Main content
st.title("📊 System Statistics")
st.markdown("Overview of the RAG Knowledge Assistant system")

# Refresh button
if st.button("🔄 Refresh Stats", use_container_width=True):
    st.rerun()

# Get stats
with st.spinner("Loading statistics..."):
    stats = make_api_request("/api/v1/stats")
    
    if stats:
        # Top metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Repositories", stats['total_repos'])
        
        with col2:
            st.metric("Total Files", stats['total_files'])
        
        with col3:
            st.metric("Total Chunks", stats['total_chunks'])
        
        with col4:
            if stats.get('cache_hit_rate') is not None:
                st.metric("Cache Hit Rate", f"{stats['cache_hit_rate']:.1%}")
            else:
                st.metric("Cache Hit Rate", "N/A")
        
        st.divider()
        
        # Model information
        st.subheader("🤖 Model Configuration")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Embedding Model**")
            st.info(stats['embedding_model'])
            st.caption(f"Dimensions: {stats['vector_dimensions']}")
        
        with col2:
            st.markdown("**LLM Model**")
            st.info(stats['llm_model'])
        
        st.divider()
        
        # Repository breakdown
        st.subheader("📊 Repository Breakdown")
        
        repos_response = make_api_request("/api/v1/repos")
        if repos_response:
            repos = repos_response.get("repositories", [])
            
            if repos:
                # Create a bar chart of chunks per repo
                import pandas as pd
                
                df = pd.DataFrame([
                    {
                        'Repository': repo['repo'],
                        'Files': repo['total_files'],
                        'Chunks': repo['total_chunks']
                    }
                    for repo in repos
                ])
                
                # Display as table
                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )
                
                # Bar chart
                st.bar_chart(df.set_index('Repository')['Chunks'])
        
        st.divider()
        
        # Prometheus metrics link
        st.subheader("📈 Advanced Metrics")
        st.markdown(
            f"For detailed metrics, visit [Prometheus Metrics]({API_URL}/metrics) "
            "or use Grafana dashboards (if configured)."
        )
