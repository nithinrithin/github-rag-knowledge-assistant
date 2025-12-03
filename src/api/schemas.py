"""
Pydantic models for API request and response validation.
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# Request Models
class AskRequest(BaseModel):
    """Request body for the /ask endpoint."""
    query: str = Field(..., min_length=1, max_length=1000, description="The question to ask")
    top_k: Optional[int] = Field(5, ge=1, le=20, description="Number of documents to retrieve")
    repo_filter: Optional[str] = Field(None, description="Filter results to specific repository (format: owner/repo)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "How do I configure authentication?",
                "top_k": 5,
                "repo_filter": "microsoft/vscode"
            }
        }


class SearchRequest(BaseModel):
    """Request body for the /search endpoint."""
    query: str = Field(..., min_length=1, max_length=1000, description="The search query")
    top_k: Optional[int] = Field(10, ge=1, le=50, description="Number of results to return")
    repo_filter: Optional[str] = Field(None, description="Filter results to specific repository")
    min_score: Optional[float] = Field(0.0, ge=0.0, le=1.0, description="Minimum similarity score threshold")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "docker configuration",
                "top_k": 10,
                "min_score": 0.7
            }
        }


class AddRepoRequest(BaseModel):
    """Request body for adding a new repository."""
    repo_url: str = Field(..., description="GitHub repository URL or owner/repo format")
    branch: str = Field("main", description="Branch to index")
    enabled: bool = Field(True, description="Whether to enable this repository")
    
    class Config:
        json_schema_extra = {
            "example": {
                "repo_url": "https://github.com/microsoft/vscode",
                "branch": "main",
                "enabled": True
            }
        }


class RefreshRepoRequest(BaseModel):
    """Request body for refreshing a specific repository."""
    repo: str = Field(..., description="Repository to refresh (format: owner/repo)")
    force: bool = Field(False, description="Force refresh even if cache is valid")
    
    class Config:
        json_schema_extra = {
            "example": {
                "repo": "microsoft/vscode",
                "force": False
            }
        }


# Response Models
class Source(BaseModel):
    """Information about a source document."""
    file: str = Field(..., description="File path in repository")
    repo: str = Field(..., description="Repository name (owner/repo)")
    url: str = Field(..., description="GitHub URL to the file")
    score: float = Field(..., description="Relevance score (0-1)")
    content: str = Field(..., description="Excerpt from the document")


class AskResponse(BaseModel):
    """Response from the /ask endpoint."""
    answer: str = Field(..., description="Generated answer to the question")
    sources: List[Source] = Field(..., description="Source documents used to generate the answer")
    latency_ms: float = Field(..., description="Time taken to generate answer in milliseconds")
    model: str = Field(..., description="LLM model used for generation")
    
    class Config:
        json_schema_extra = {
            "example": {
                "answer": "To configure authentication, you need to set the AUTH_METHOD environment variable...",
                "sources": [
                    {
                        "file": "docs/authentication.md",
                        "repo": "microsoft/vscode",
                        "url": "https://github.com/microsoft/vscode/blob/main/docs/authentication.md",
                        "score": 0.92,
                        "content": "# Authentication\n\nVSCode supports multiple authentication methods..."
                    }
                ],
                "latency_ms": 1234.56,
                "model": "mistral-7b-openorca.Q4_0.gguf"
            }
        }


class SearchResult(BaseModel):
    """A single search result."""
    file: str
    repo: str
    url: str
    score: float
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    """Response from the /search endpoint."""
    results: List[SearchResult]
    query: str
    total_results: int
    latency_ms: float


class RepoStats(BaseModel):
    """Statistics for a single repository."""
    repo: str
    total_files: int
    total_chunks: int
    last_indexed: Optional[str] = None
    last_sha: Optional[str] = None


class ReposResponse(BaseModel):
    """Response from the /repos endpoint."""
    repositories: List[RepoStats]
    total_repos: int


class AddRepoResponse(BaseModel):
    """Response from adding a new repository."""
    repo: str
    status: str
    message: str
    files_indexed: int = 0
    chunks_created: int = 0


class DeleteRepoResponse(BaseModel):
    """Response from deleting a repository."""
    repo: str
    status: str
    message: str
    chunks_removed: int = 0


class RefreshResponse(BaseModel):
    """Response from the /repos/refresh endpoint."""
    repo: str
    status: str
    files_processed: int
    chunks_added: int
    latency_ms: float
    message: str


class StatsResponse(BaseModel):
    """Response from the /stats endpoint."""
    total_repos: int
    total_files: int
    total_chunks: int
    vector_dimensions: int
    embedding_model: str
    llm_model: str
    cache_hit_rate: Optional[float] = None


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str
    detail: Optional[str] = None
    status_code: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "Validation Error",
                "detail": "Query must be between 1 and 1000 characters",
                "status_code": 422
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    models_loaded: bool
    vector_store_loaded: bool
