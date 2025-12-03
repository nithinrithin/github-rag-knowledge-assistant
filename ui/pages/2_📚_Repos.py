"""
Repositories page for managing indexed repositories.
"""
import streamlit as st
import requests
import os
from typing import Dict

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="Repositories - RAG Knowledge Assistant",
    page_icon="📚",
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
            response = requests.get(url, headers=headers, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        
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
st.title("📚 Indexed Repositories")
st.markdown("View and manage repositories in the knowledge base")

# Refresh section
st.subheader("🔄 Refresh Repository")
col1, col2, col3 = st.columns([3, 1, 1])

with col1:
    refresh_repo = st.text_input(
        "Repository to refresh",
        placeholder="owner/repo",
        help="Enter repository in format: owner/repo"
    )

with col2:
    force_refresh = st.checkbox("Force", help="Force refresh even if cache is valid")

with col3:
    st.write("")  # Spacer
    st.write("")  # Spacer
    if st.button("🔄 Refresh", type="primary", use_container_width=True):
        if not refresh_repo:
            st.warning("Please enter a repository name")
        elif not st.session_state.api_key:
            st.warning("⚠️ Please enter your API key")
        else:
            with st.spinner("Starting refresh..."):
                request_data = {
                    "repo": refresh_repo,
                    "force": force_refresh
                }
                response = make_api_request("/api/v1/repos/refresh", method="POST", data=request_data)
                
                if response:
                    st.success(f"✅ {response['message']}")
                    st.info("The refresh task is running in the background. Check back in a moment.")

st.divider()

# List repositories
st.subheader("📊 Repository Statistics")

if st.button("🔄 Reload List", use_container_width=True):
    st.rerun()

with st.spinner("Loading repositories..."):
    response = make_api_request("/api/v1/repos")
    
    if response:
        repos = response.get("repositories", [])
        total_repos = response.get("total_repos", 0)
        
        if total_repos == 0:
            st.info("No repositories indexed yet. Use the refresh section above to add a repository.")
        else:
            st.success(f"Total repositories: {total_repos}")
            
            # Display as cards
            for repo in repos:
                with st.container():
                    col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
                    
                    with col1:
                        st.markdown(f"### 📦 {repo['repo']}")
                        if repo.get('last_indexed'):
                            st.caption(f"Last indexed: {repo['last_indexed']}")
                    
                    with col2:
                        st.metric("Files", repo['total_files'])
                    
                    with col3:
                        st.metric("Chunks", repo['total_chunks'])
                    
                    with col4:
                        st.write("")  # Spacer
                        if st.button("🔄", key=f"refresh_{repo['repo']}", help=f"Refresh {repo['repo']}"):
                            with st.spinner("Starting refresh..."):
                                request_data = {
                                    "repo": repo['repo'],
                                    "force": True
                                }
                                resp = make_api_request("/api/v1/repos/refresh", method="POST", data=request_data)
                                if resp:
                                    st.success(f"✅ Refresh started for {repo['repo']}")
                    
                    st.divider()
