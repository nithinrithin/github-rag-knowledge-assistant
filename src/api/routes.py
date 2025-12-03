"""
API routes for the RAG Knowledge Assistant.
"""
import time
from typing import List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks

from .schemas import (
    AskRequest, AskResponse, SearchRequest, SearchResponse, SearchResult,
    ReposResponse, RepoStats, AddRepoRequest, AddRepoResponse, DeleteRepoResponse,
    RefreshRepoRequest, RefreshResponse, StatsResponse, HealthResponse, Source
)
from .dependencies import (
    get_qa_pipeline, get_retriever, get_vector_store, get_settings,
    get_embedder
)
from .auth import require_api_key
from ..rag.qa_pipeline import QAPipeline
from ..rag.retriever import Retriever
from ..embeddings.vector_store import VectorStore
from ..embeddings.embedder import Embedder
from ..config import Settings
from ..ingestion.repo_fetcher import RepoFetcher
from ..ingestion.doc_parser import DocParser
from ..ingestion.chunker import Chunker
from ..utils.logger import setup_logger
from ..utils.observability import metrics_collector

logger = setup_logger(__name__)
router = APIRouter(prefix="/api/v1", tags=["RAG API"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    qa_pipeline: QAPipeline = Depends(get_qa_pipeline),
    vector_store: VectorStore = Depends(get_vector_store)
):
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        models_loaded=qa_pipeline is not None,
        vector_store_loaded=vector_store is not None
    )


@router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    qa_pipeline: QAPipeline = Depends(get_qa_pipeline)
):
    """
    Ask a question and get an AI-generated answer with sources.
    
    This endpoint:
    1. Retrieves relevant documentation chunks using semantic search
    2. Generates an answer using the local LLM (GPT4All)
    3. Returns the answer with source citations
    """
    try:
        start_time = time.time()
        
        logger.info(f"Processing question: {request.query[:100]}...")
        
        # Ask the QA pipeline
        result = await qa_pipeline.ask(
            query=request.query,
            top_k=request.top_k,
            repo_filter=request.repo_filter
        )
        
        # Convert to response format
        sources = [
            Source(
                file=src['file'],
                repo=src['repo'],
                url=src['url'],
                score=src['score'],
                content=src['content']
            )
            for src in result['sources']
        ]
        
        response = AskResponse(
            answer=result['answer'],
            sources=sources,
            latency_ms=result['latency_ms'],
            model=result.get('model', 'unknown')
        )
        
        # Track metrics
        metrics_collector.track_query_success()
        total_latency = (time.time() - start_time) * 1000
        metrics_collector.track_latency("ask_endpoint", total_latency)
        
        logger.info(f"Question answered in {total_latency:.2f}ms")
        return response
        
    except Exception as e:
        logger.error(f"Error processing question: {e}", exc_info=True)
        metrics_collector.track_query_error()
        raise HTTPException(status_code=500, detail=f"Error processing question: {str(e)}")


@router.post("/search", response_model=SearchResponse)
async def search_documents(
    request: SearchRequest,
    retriever: Retriever = Depends(get_retriever)
):
    """
    Search for relevant documents without generating an answer.
    
    This endpoint performs semantic search and returns matching document chunks.
    Useful for exploring the knowledge base or debugging retrieval.
    """
    try:
        start_time = time.time()
        
        logger.info(f"Searching for: {request.query[:100]}...")
        
        # Build filters
        filters = {}
        if request.repo_filter:
            filters['repo_name'] = request.repo_filter
        
        # Retrieve documents (run in thread pool to avoid blocking)
        import asyncio
        from functools import partial
        loop = asyncio.get_event_loop()
        retrieve_func = partial(
            retriever.retrieve,
            query=request.query,
            top_k=request.top_k,
            filters=filters if filters else None,
            min_score=request.min_score
        )
        docs = await loop.run_in_executor(None, retrieve_func)
        
        # Convert to response format
        results = [
            SearchResult(
                file=doc['metadata'].get('file_path', 'Unknown'),
                repo=doc['metadata'].get('repo_name', 'Unknown'),
                url=doc['metadata'].get('file_url', ''),
                score=doc.get('similarity', 0.0),
                content=doc.get('text', ''),
                metadata=doc.get('metadata', {})
            )
            for doc in docs
        ]
        
        latency_ms = (time.time() - start_time) * 1000
        metrics_collector.track_latency("search_endpoint", latency_ms)
        
        response = SearchResponse(
            results=results,
            query=request.query,
            total_results=len(results),
            latency_ms=latency_ms
        )
        
        logger.info(f"Search returned {len(results)} results in {latency_ms:.2f}ms")
        return response
        
    except Exception as e:
        logger.error(f"Error searching documents: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error searching documents: {str(e)}")


@router.get("/repos", response_model=ReposResponse)
async def get_repositories(
    vector_store: VectorStore = Depends(get_vector_store)
):
    """
    Get list of all indexed repositories with statistics.
    """
    try:
        repos_stats = vector_store.get_indexed_repos()  # Returns a list of dicts
        
        repositories = [
            RepoStats(
                repo=stats['name'],
                total_files=stats.get('file_count', 0),
                total_chunks=stats.get('document_count', 0),
                last_indexed=stats.get('last_indexed'),
                last_sha=stats.get('last_sha')
            )
            for stats in repos_stats
        ]
        
        return ReposResponse(
            repositories=repositories,
            total_repos=len(repositories)
        )
        
    except Exception as e:
        logger.error(f"Error getting repositories: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting repositories: {str(e)}")


@router.post("/repos", response_model=AddRepoResponse)
async def add_repository(
    request: AddRepoRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    embedder: Embedder = Depends(get_embedder),
    vector_store: VectorStore = Depends(get_vector_store)
):
    """
    Add a new repository and trigger initial indexing.
    
    This endpoint:
    1. Parses the repository URL to extract owner/repo
    2. Starts background indexing task
    3. Returns immediately with status
    """
    try:
        # Extract repo name from URL
        import re
        repo_url = request.repo_url.strip()
        
        # Handle both URL formats: https://github.com/owner/repo or owner/repo
        match = re.search(r'github\.com/([^/]+/[^/]+)', repo_url)
        if match:
            repo = match.group(1).rstrip('/.git')
        else:
            repo = repo_url.rstrip('/.git')
        
        # Validate format
        if '/' not in repo or repo.count('/') != 1:
            raise HTTPException(
                status_code=400,
                detail="Invalid repository format. Use 'owner/repo' or 'https://github.com/owner/repo'"
            )
        
        logger.info(f"Adding new repository: {repo}")
        
        # Add to background indexing
        background_tasks.add_task(
            _refresh_repo_task,
            repo=repo,
            force=True,
            settings=settings,
            embedder=embedder,
            vector_store=vector_store
        )
        
        return AddRepoResponse(
            repo=repo,
            status="indexing",
            message=f"Repository {repo} added successfully. Indexing started in background."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding repository: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error adding repository: {str(e)}")


@router.delete("/repos/{owner}/{repo_name}", response_model=DeleteRepoResponse)
async def delete_repository(
    owner: str,
    repo_name: str,
    vector_store: VectorStore = Depends(get_vector_store)
):
    """
    Delete a repository and all its indexed data.
    
    This endpoint:
    1. Finds all chunks belonging to the repository
    2. Removes them from the vector store
    3. Saves the updated vector store
    4. Returns count of removed chunks
    """
    try:
        repo = f"{owner}/{repo_name}"
        logger.info(f"Deleting repository: {repo}")
        
        # Find all documents for this repo
        doc_ids_to_delete = []
        for doc_id, doc_data in vector_store.metadata.items():
            metadata = doc_data.get('metadata', {})
            if metadata.get('repo_name') == repo:
                doc_ids_to_delete.append(doc_id)
        
        if not doc_ids_to_delete:
            raise HTTPException(
                status_code=404,
                detail=f"Repository {repo} not found or has no indexed data"
            )
        
        # Delete documents
        vector_store.delete_documents(doc_ids_to_delete)
        vector_store.save()
        
        logger.info(f"Deleted {len(doc_ids_to_delete)} chunks from {repo}")
        
        return DeleteRepoResponse(
            repo=repo,
            status="deleted",
            message=f"Successfully removed {len(doc_ids_to_delete)} chunks from {repo}",
            chunks_removed=len(doc_ids_to_delete)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting repository: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting repository: {str(e)}")


async def _refresh_repo_task(
    repo: str,
    force: bool,
    settings: Settings,
    embedder: Embedder,
    vector_store: VectorStore
):
    """Background task to refresh a repository."""
    try:
        logger.info(f"Starting refresh for repo: {repo}")
        start_time = time.time()
        
        # Initialize components
        fetcher = RepoFetcher(github_token=settings.github_token)
        parser = DocParser()
        # Use nested chunking config from settings
        chunker = Chunker(
            chunk_size=settings.chunking.chunk_size,
            chunk_overlap=settings.chunking.chunk_overlap
        )
        
        # Fetch documents
        docs = fetcher.fetch_repo_docs(repo, force_refresh=force)
        logger.info(f"Fetched {len(docs)} files from {repo}")
        
        # Parse and chunk
        all_chunks = []
        for doc in docs:
            try:
                file_path = doc.get('file_path', doc.get('file', 'unknown'))
                file_url = doc.get('file_url', doc.get('url', ''))
                parsed_text = parser.parse(doc['content'], file_path)
                chunks = chunker.chunk_document(
                    content=parsed_text,
                    metadata={
                        'file_path': file_path,
                        'repo_name': repo,
                        'repo_url': f"https://github.com/{repo}",
                        'file_url': file_url,
                        'sha': doc.get('sha', ''),
                        'size': doc.get('size', 0)
                    }
                )
                all_chunks.extend(chunks)
            except Exception as e:
                file_path = doc.get('file_path', doc.get('file', 'unknown'))
                logger.error(f"Error processing file {file_path}: {e}")
                continue
        
        logger.info(f"Created {len(all_chunks)} chunks from {repo}")
        
        # Remove old documents for this repo
        old_doc_ids = []
        for doc_id, doc_data in vector_store.metadata.items():
            metadata = doc_data.get('metadata', {})
            if metadata.get('repo_name') == repo:
                old_doc_ids.append(doc_id)
        
        if old_doc_ids:
            vector_store.delete_documents(old_doc_ids)
            logger.info(f"Removed {len(old_doc_ids)} old chunks from {repo}")
        
        # Generate embeddings and add to vector store
        texts = [chunk.page_content for chunk in all_chunks]
        metadatas = [chunk.metadata for chunk in all_chunks]
        
        embeddings = embedder.embed_documents(texts)
        vector_store.add_documents(embeddings, texts, metadatas)
        
        # Save vector store
        vector_store.save()
        
        latency_ms = (time.time() - start_time) * 1000
        logger.info(f"Refresh completed for {repo} in {latency_ms:.2f}ms")
        
        # Track metrics
        metrics_collector.track_cache_miss()  # Refresh means cache was bypassed/expired
        
    except Exception as e:
        logger.error(f"Error in refresh task for {repo}: {e}", exc_info=True)
        raise


@router.post("/index")
async def index_all_repositories(
    settings: Settings = Depends(get_settings),
    embedder: Embedder = Depends(get_embedder),
    vector_store: VectorStore = Depends(get_vector_store)
):
    """Index (or re-index) all enabled repositories from configuration.

    This runs sequentially (blocking) so the client sees progress on completion.
    For large repos consider using background tasks per repo.
    """
    start_time = time.time()
    indexed = []
    errors = {}

    # Determine repositories from settings
    repos = settings.github_repos
    if not repos:
        return {
            "status": "no_repos_configured",
            "repos_indexed": 0,
            "total_files": 0,
            "total_chunks": 0,
            "latency_ms": (time.time() - start_time) * 1000,
            "errors": {},
        }

    for repo_url in repos:
        try:
            logger.info(f"Indexing repository: {repo_url}")
            # Convert full URL to owner/repo
            if repo_url.startswith("https://github.com/"):
                repo_name = repo_url.replace("https://github.com/", "").rstrip('/')
            else:
                repo_name = repo_url

            await _refresh_repo_task(
                repo=repo_name,
                force=True,
                settings=settings,
                embedder=embedder,
                vector_store=vector_store
            )
            indexed.append(repo_name)
        except Exception as e:
            errors[repo_url] = str(e)
            logger.error(f"Failed indexing {repo_url}: {e}")

    # Gather stats from vector store
    repos_stats = vector_store.get_indexed_repos()
    # repos_stats is a list of dicts with 'file_count' and 'document_count'
    if repos_stats:
        total_files = sum(stats.get('file_count', 0) for stats in repos_stats)
        total_chunks = sum(stats.get('document_count', 0) for stats in repos_stats)
    else:
        total_files = 0
        total_chunks = 0

    latency_ms = (time.time() - start_time) * 1000

    return {
        "status": "completed" if not errors else "partial",
        "repos_indexed": len(indexed),
        "indexed": indexed,
        "errors": errors,
        "total_files": total_files,
        "total_chunks": total_chunks,
        "latency_ms": latency_ms,
    }


@router.post("/repos/refresh", response_model=RefreshResponse)
async def refresh_repository(
    request: RefreshRepoRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    embedder: Embedder = Depends(get_embedder),
    vector_store: VectorStore = Depends(get_vector_store)
):
    """
    Refresh (re-index) a specific repository.
    
    This endpoint:
    1. Fetches latest documents from GitHub
    2. Re-parses and re-chunks all files
    3. Updates the vector store with new embeddings
    
    The operation runs in the background, so this endpoint returns immediately.
    """
    try:
        # Validate repo format
        if '/' not in request.repo:
            raise HTTPException(
                status_code=400,
                detail="Repository must be in format 'owner/repo'"
            )
        
        # Add to background tasks
        background_tasks.add_task(
            _refresh_repo_task,
            repo=request.repo,
            force=request.force,
            settings=settings,
            embedder=embedder,
            vector_store=vector_store
        )
        
        return RefreshResponse(
            repo=request.repo,
            status="in_progress",
            files_processed=0,
            chunks_added=0,
            latency_ms=0.0,
            message=f"Refresh task started for {request.repo}. This will run in the background."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting refresh task: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error starting refresh: {str(e)}")


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    vector_store: VectorStore = Depends(get_vector_store),
    settings: Settings = Depends(get_settings)
):
    """
    Get system statistics and metrics.
    """
    try:
        repos_stats = vector_store.get_indexed_repos()  # Returns a list of dicts
        
        total_files = sum(stats.get('file_count', 0) for stats in repos_stats)
        total_chunks = sum(stats.get('document_count', 0) for stats in repos_stats)
        
        # Calculate cache hit rate if we have metrics
        cache_hit_rate = None
        try:
            # This would need to be implemented in metrics_collector
            # For now, return None
            pass
        except:
            pass
        
        return StatsResponse(
            total_repos=len(repos_stats),
            total_files=total_files,
            total_chunks=total_chunks,
            vector_dimensions=settings.embeddings.dimension,
            embedding_model=settings.embeddings.model,
            llm_model=settings.llm.model,
            cache_hit_rate=cache_hit_rate
        )
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting stats: {str(e)}")
