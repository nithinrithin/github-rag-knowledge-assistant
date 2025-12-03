"""
Streamlit UI for the RAG Knowledge Assistant.

A simple chat interface that communicates with the FastAPI backend.
"""
import streamlit as st
import requests
import os
from typing import Dict, Any, List

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000")
DEFAULT_API_KEY = os.getenv("API_KEY", "")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "300"))  # Default 5 minutes for LLM responses

# Page config
st.set_page_config(
    page_title="RAG Knowledge Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
.source-box {
    background-color: #f0f2f6;
    padding: 15px;
    border-radius: 5px;
    margin: 10px 0;
    border-left: 4px solid #4CAF50;
}
.source-header {
    font-weight: bold;
    color: #1f77b4;
    margin-bottom: 5px;
}
.source-score {
    color: #666;
    font-size: 0.9em;
}
.answer-box {
    background-color: #e3f2fd;
    padding: 20px;
    border-radius: 10px;
    margin: 20px 0;
}
</style>
""", unsafe_allow_html=True)


def make_api_request(endpoint: str, method: str = "GET", data: Dict = None) -> Dict:
    """
    Make a request to the FastAPI backend.
    
    Args:
        endpoint: API endpoint (e.g., "/api/v1/ask")
        method: HTTP method (GET or POST)
        data: Request body for POST requests
        
    Returns:
        Response JSON
    """
    headers = {}
    if st.session_state.get("api_key"):
        headers["X-API-Key"] = st.session_state.api_key
    
    url = f"{API_URL}{endpoint}"
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=API_TIMEOUT)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=API_TIMEOUT)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        response.raise_for_status()
        return response.json()
        
    except requests.exceptions.Timeout:
        st.error("⏱️ Request timed out. The server might be loading models or processing a complex query.")
        return None
    except requests.exceptions.RequestException as e:
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json().get('detail', str(e))
            except:
                error_detail = str(e)
        else:
            error_detail = str(e)
        st.error(f"❌ API Error: {error_detail}")
        return None


def format_sources(sources: List[Dict]) -> None:
    """Display sources in a nice format."""
    st.markdown("### 📚 Sources")
    
    for i, source in enumerate(sources, 1):
        with st.expander(f"Source {i}: {source['file']} (Score: {source['score']:.2f})"):
            st.markdown(f"**Repository:** `{source['repo']}`")
            st.markdown(f"**Score:** {source['score']:.3f}")
            st.markdown(f"**URL:** [{source['file']}]({source['url']})")
            st.markdown("**Content:**")
            st.code(source['content'][:500] + ("..." if len(source['content']) > 500 else ""))


# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "api_key" not in st.session_state:
    st.session_state.api_key = DEFAULT_API_KEY


# Sidebar
with st.sidebar:
    st.title("⚙️ Configuration")
    
    # API Key input
    api_key_input = st.text_input(
        "API Key (Optional)",
        value=st.session_state.api_key,
        type="password",
        help="Leave empty when API_KEYS is not configured in backend .env file"
    )
    if api_key_input != st.session_state.api_key:
        st.session_state.api_key = api_key_input
    
    # API URL input
    api_url_input = st.text_input(
        "API URL",
        value=API_URL,
        help="FastAPI backend URL"
    )
    if api_url_input != API_URL:
        API_URL = api_url_input
    
    st.divider()
    
    # Query settings
    st.subheader("🔧 Query Settings")
    top_k = st.slider("Number of sources", min_value=1, max_value=10, value=5)
    repo_filter = st.text_input(
        "Filter by repository",
        placeholder="e.g., microsoft/vscode",
        help="Leave empty to search all repositories"
    )
    
    st.divider()
    
    # Health check
    st.subheader("🏥 Health Status")
    if st.button("Check API Health"):
        with st.spinner("Checking..."):
            health = make_api_request("/api/v1/health")
            if health:
                st.success("✅ API is healthy")
                st.json(health)
    
    st.divider()
    
    # Clear chat
    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.rerun()


# Main content
st.title("🤖 RAG Knowledge Assistant")
st.markdown("Ask questions about your indexed GitHub repositories!")

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # Display sources if available
        if message["role"] == "assistant" and "sources" in message:
            format_sources(message["sources"])

# Chat input
if prompt := st.chat_input("Ask a question about your documentation..."):
    # Add user message to chat
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Get response from API
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Prepare request
            request_data = {
                "query": prompt,
                "top_k": top_k
            }
            if repo_filter:
                request_data["repo_filter"] = repo_filter
            
            # Make API call
            response = make_api_request("/api/v1/ask", method="POST", data=request_data)
            
            if response:
                # Display answer
                answer = response["answer"]
                st.markdown(answer)
                
                # Display sources
                sources = response.get("sources", [])
                if sources:
                    format_sources(sources)
                
                # Display metadata
                st.caption(f"⏱️ Latency: {response['latency_ms']:.2f}ms | 🤖 Model: {response['model']}")
                
                # Add to chat history
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                    "metadata": {
                        "latency_ms": response["latency_ms"],
                        "model": response["model"]
                    }
                })
            else:
                error_msg = "❌ Failed to get response from the API. Check your configuration."
                st.error(error_msg)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg
                })


# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666; font-size: 0.9em;'>
    RAG Knowledge Assistant | Built with Streamlit & FastAPI
</div>
""", unsafe_allow_html=True)
