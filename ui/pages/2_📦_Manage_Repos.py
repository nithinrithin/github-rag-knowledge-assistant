"""
Repository Management Page - Add, Delete, and Refresh repositories.
"""
import streamlit as st
import requests
import os
from typing import Dict

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "300"))  # Default 5 minutes

st.set_page_config(
    page_title="Manage Repositories",
    page_icon="📦",
    layout="wide"
)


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
        elif method == "DELETE":
            response = requests.delete(url, headers=headers, timeout=API_TIMEOUT)
        
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"❌ API Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json().get('detail', str(e))
                st.error(f"Details: {error_detail}")
            except:
                pass
        return None


# Page title
st.title("📦 Repository Management")
st.markdown("Add, remove, and manage your indexed GitHub repositories")

st.divider()

# Add Repository Section
st.header("➕ Add New Repository")
st.markdown("Add a new GitHub repository to index its documentation")

with st.form("add_repo_form", clear_on_submit=True):
    col1, col2 = st.columns([3, 1])
    
    with col1:
        repo_url = st.text_input(
            "Repository URL or owner/repo",
            placeholder="https://github.com/owner/repo or owner/repo",
            help="Enter a GitHub repository URL or in owner/repo format"
        )
    
    with col2:
        branch = st.text_input(
            "Branch",
            value="main",
            help="Branch to index (default: main)"
        )
    
    submit_button = st.form_submit_button("🚀 Add & Start Indexing", use_container_width=True, type="primary")
    
    if submit_button:
        if not repo_url:
            st.warning("⚠️ Please enter a repository URL")
        else:
            with st.spinner(f"Adding repository {repo_url}..."):
                response = make_api_request(
                    "/api/v1/repos",
                    method="POST",
                    data={
                        "repo_url": repo_url,
                        "branch": branch,
                        "enabled": True
                    }
                )
                
                if response:
                    st.success(f"✅ {response.get('message', 'Repository added successfully')}")
                    st.info(f"📊 Status: {response.get('status', 'unknown')}")
                    st.info("💡 Indexing is running in the background. Refresh the page to see progress.")
                    st.rerun()

st.divider()

# List Repositories
st.header("📚 Indexed Repositories")
st.markdown("View and manage all indexed repositories")

# Fetch repositories
with st.spinner("Loading repositories..."):
    repos_response = make_api_request("/api/v1/repos")

if repos_response:
    repositories = repos_response.get('repositories', [])
    
    if not repositories:
        st.info("📭 No repositories indexed yet. Add one above to get started!")
    else:
        st.success(f"Found {len(repositories)} indexed repository(ies)")
        
        # Display each repository
        for idx, repo_info in enumerate(repositories, 1):
            with st.container():
                # Create columns for layout
                col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
                
                with col1:
                    st.markdown(f"### {idx}. {repo_info['repo']}")
                    if repo_info.get('last_indexed'):
                        st.caption(f"Last indexed: {repo_info['last_indexed']}")
                
                with col2:
                    st.metric("📄 Files", repo_info.get('total_files', 0))
                
                with col3:
                    st.metric("📦 Chunks", repo_info.get('total_chunks', 0))
                
                with col4:
                    # Action buttons
                    col_refresh, col_delete = st.columns(2)
                    
                    with col_refresh:
                        if st.button("🔄", key=f"refresh_{repo_info['repo']}", help="Refresh repository"):
                            with st.spinner(f"Refreshing {repo_info['repo']}..."):
                                refresh_response = make_api_request(
                                    "/api/v1/repos/refresh",
                                    method="POST",
                                    data={
                                        "repo": repo_info['repo'],
                                        "force": False
                                    }
                                )
                                
                                if refresh_response:
                                    st.success(f"✅ Refresh started for {repo_info['repo']}")
                                    st.info(refresh_response.get('message', 'Indexing in background'))
                                    st.rerun()
                    
                    with col_delete:
                        if st.button("🗑️", key=f"delete_{repo_info['repo']}", help="Delete repository", type="secondary"):
                            # Confirm deletion
                            if st.session_state.get(f"confirm_delete_{repo_info['repo']}", False):
                                owner, repo_name = repo_info['repo'].split('/')
                                with st.spinner(f"Deleting {repo_info['repo']}..."):
                                    delete_response = make_api_request(
                                        f"/api/v1/repos/{owner}/{repo_name}",
                                        method="DELETE"
                                    )
                                    
                                    if delete_response:
                                        st.success(f"✅ {delete_response.get('message', 'Repository deleted')}")
                                        st.info(f"🗑️ Removed {delete_response.get('chunks_removed', 0)} chunks")
                                        st.rerun()
                                
                                # Reset confirmation
                                st.session_state[f"confirm_delete_{repo_info['repo']}"] = False
                            else:
                                # Request confirmation
                                st.session_state[f"confirm_delete_{repo_info['repo']}"] = True
                                st.warning(f"⚠️ Click delete again to confirm removal of {repo_info['repo']}")
                
                st.divider()
else:
    st.error("❌ Failed to load repositories. Please check if the API is running.")

# Footer info
st.divider()
st.markdown("""
### 💡 Tips
- **Add Repository**: Enter a GitHub URL to start indexing. Indexing runs in the background.
- **Refresh (🔄)**: Re-index to get the latest changes. Uses smart caching based on commit SHA.
- **Delete (🗑️)**: Remove all indexed data for a repository. Click twice to confirm.
- **GitHub Token**: Configured in `.env` file, shared across all repositories.
""")
