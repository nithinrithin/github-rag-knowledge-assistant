"""
GitHub webhook handler for automatic repository updates.

When a repository is updated (push event), this handler:
1. Verifies the webhook signature (HMAC-SHA256)
2. Parses the push event payload
3. Checks if any documentation files were modified
4. Triggers re-indexing of the affected repository
"""
import hmac
import hashlib
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks, Depends

from ..config import load_config, Settings
from ..api.dependencies import get_embedder, get_vector_store
from ..embeddings.embedder import Embedder
from ..embeddings.vector_store import VectorStore
from ..ingestion.repo_fetcher import RepoFetcher
from ..ingestion.doc_parser import DocParser
from ..ingestion.chunker import Chunker
from ..utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks"])

# Documentation file extensions to watch
DOC_EXTENSIONS = {'.md', '.rst', '.txt', '.yaml', '.yml', '.json'}


def verify_webhook_signature(payload: bytes, signature_header: str, secret: str) -> bool:
    """
    Verify GitHub webhook signature using HMAC-SHA256.
    
    Args:
        payload: Raw request body
        signature_header: Value from X-Hub-Signature-256 header
        secret: Webhook secret configured in GitHub
        
    Returns:
        True if signature is valid, False otherwise
    """
    if not signature_header:
        logger.warning("No signature header provided")
        return False
    
    if not signature_header.startswith("sha256="):
        logger.warning("Invalid signature format")
        return False
    
    # Extract signature from header
    expected_signature = signature_header[7:]  # Remove 'sha256=' prefix
    
    # Compute HMAC
    mac = hmac.new(secret.encode(), msg=payload, digestmod=hashlib.sha256)
    computed_signature = mac.hexdigest()
    
    # Constant-time comparison to prevent timing attacks
    is_valid = hmac.compare_digest(computed_signature, expected_signature)
    
    if not is_valid:
        logger.warning(f"Signature mismatch: expected {expected_signature[:16]}..., got {computed_signature[:16]}...")
    
    return is_valid


def extract_repo_info(payload: Dict[str, Any]) -> Optional[str]:
    """
    Extract repository information from webhook payload.
    
    Args:
        payload: Webhook payload dictionary
        
    Returns:
        Repository name in format "owner/repo" or None if not found
    """
    try:
        repo_full_name = payload.get("repository", {}).get("full_name")
        if repo_full_name:
            logger.debug(f"Extracted repo: {repo_full_name}")
            return repo_full_name
    except Exception as e:
        logger.error(f"Error extracting repo info: {e}")
    
    return None


def has_doc_file_changes(payload: Dict[str, Any]) -> bool:
    """
    Check if the push event includes changes to documentation files.
    
    Args:
        payload: Webhook payload dictionary
        
    Returns:
        True if documentation files were modified, False otherwise
    """
    try:
        commits = payload.get("commits", [])
        
        for commit in commits:
            # Check added files
            for file_path in commit.get("added", []):
                if any(file_path.endswith(ext) for ext in DOC_EXTENSIONS):
                    logger.info(f"Doc file added: {file_path}")
                    return True
            
            # Check modified files
            for file_path in commit.get("modified", []):
                if any(file_path.endswith(ext) for ext in DOC_EXTENSIONS):
                    logger.info(f"Doc file modified: {file_path}")
                    return True
            
            # Check removed files
            for file_path in commit.get("removed", []):
                if any(file_path.endswith(ext) for ext in DOC_EXTENSIONS):
                    logger.info(f"Doc file removed: {file_path}")
                    return True
        
        logger.debug("No documentation file changes detected")
        return False
        
    except Exception as e:
        logger.error(f"Error checking for doc file changes: {e}")
        return False


async def reindex_repository(
    repo: str,
    settings: Settings,
    embedder: Embedder,
    vector_store: VectorStore
):
    """
    Background task to re-index a repository after webhook trigger.
    
    This is the same logic as the /repos/refresh endpoint.
    """
    try:
        logger.info(f"[Webhook] Starting re-index for repo: {repo}")
        
        # Initialize components
        fetcher = RepoFetcher(github_token=settings.github_token)
        parser = DocParser()
        chunker = Chunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap
        )
        
        # Fetch documents (force refresh to get latest)
        docs = await fetcher.fetch_repo_docs(repo, force_refresh=True)
        logger.info(f"[Webhook] Fetched {len(docs)} files from {repo}")
        
        # Parse and chunk
        all_chunks = []
        for doc in docs:
            try:
                parsed_text = parser.parse(doc['content'], doc['file'])
                chunks = chunker.chunk_document(
                    text=parsed_text,
                    metadata={
                        'file': doc['file'],
                        'repo': repo,
                        'url': doc['url'],
                        'sha': doc['sha'],
                        'size': doc['size']
                    }
                )
                all_chunks.extend(chunks)
            except Exception as e:
                logger.error(f"[Webhook] Error processing file {doc['file']}: {e}")
                continue
        
        logger.info(f"[Webhook] Created {len(all_chunks)} chunks from {repo}")
        
        # Remove old documents for this repo
        old_docs = vector_store.find_by_file(repo=repo)
        if old_docs:
            old_ids = [doc['doc_id'] for doc in old_docs]
            vector_store.delete_documents(old_ids)
            logger.info(f"[Webhook] Removed {len(old_ids)} old chunks from {repo}")
        
        # Generate embeddings and add to vector store
        texts = [chunk.page_content for chunk in all_chunks]
        metadatas = [chunk.metadata for chunk in all_chunks]
        
        embeddings = await embedder.embed_documents(texts)
        vector_store.add_documents(embeddings, metadatas)
        
        # Save vector store
        vector_store.save()
        
        logger.info(f"[Webhook] Re-indexing completed for {repo}")
        
    except Exception as e:
        logger.error(f"[Webhook] Error re-indexing {repo}: {e}", exc_info=True)


@router.post("/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(load_config),
    embedder: Embedder = Depends(get_embedder),
    vector_store: VectorStore = Depends(get_vector_store)
):
    """
    Handle GitHub webhook events.
    
    This endpoint:
    1. Verifies the webhook signature
    2. Checks if the event is a push with doc file changes
    3. Triggers background re-indexing if needed
    
    To set up in GitHub:
    1. Go to repo Settings > Webhooks > Add webhook
    2. Payload URL: https://your-domain.com/api/v1/webhooks/github
    3. Content type: application/json
    4. Secret: Your webhook secret from .env
    5. Events: Just the push event
    """
    try:
        # Get signature from header
        signature = request.headers.get("X-Hub-Signature-256")
        if not signature:
            logger.warning("Webhook request without signature")
            raise HTTPException(status_code=401, detail="Missing signature")
        
        # Get raw body for signature verification
        body = await request.body()
        
        # Verify signature
        if not settings.webhook_secret:
            logger.error("Webhook secret not configured!")
            raise HTTPException(status_code=500, detail="Webhook secret not configured")
        
        if not verify_webhook_signature(body, signature, settings.webhook_secret):
            logger.warning("Invalid webhook signature")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Parse payload
        payload = await request.json()
        
        # Get event type
        event_type = request.headers.get("X-GitHub-Event")
        logger.info(f"Received GitHub webhook: {event_type}")
        
        # Only handle push events
        if event_type != "push":
            logger.info(f"Ignoring non-push event: {event_type}")
            return {"status": "ignored", "reason": "Not a push event"}
        
        # Extract repository info
        repo = extract_repo_info(payload)
        if not repo:
            logger.warning("Could not extract repository info from payload")
            raise HTTPException(status_code=400, detail="Invalid payload: missing repository info")
        
        # Check if documentation files were changed
        if not has_doc_file_changes(payload):
            logger.info(f"No documentation changes in push to {repo}, skipping re-index")
            return {"status": "ignored", "reason": "No documentation file changes"}
        
        # Trigger background re-indexing
        logger.info(f"Triggering re-index for {repo} due to documentation changes")
        background_tasks.add_task(
            reindex_repository,
            repo=repo,
            settings=settings,
            embedder=embedder,
            vector_store=vector_store
        )
        
        return {
            "status": "accepted",
            "repo": repo,
            "message": f"Re-indexing triggered for {repo}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing webhook: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing webhook: {str(e)}")


@router.get("/github/test")
async def test_webhook_config():
    """
    Test endpoint to verify webhook configuration.
    Returns whether webhook secret is configured.
    """
    settings = load_config()
    return {
        "webhook_configured": bool(settings.webhook_secret),
        "endpoint": "/api/v1/webhooks/github",
        "expected_headers": [
            "X-Hub-Signature-256",
            "X-GitHub-Event"
        ],
        "supported_events": ["push"]
    }
