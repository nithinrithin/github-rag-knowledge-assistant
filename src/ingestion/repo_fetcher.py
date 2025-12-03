"""
Repository fetcher using GitHub API (no local cloning).
Implements caching, rate limit handling, and incremental updates.
"""

import os
import json
import time
import hashlib
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from github import Github, GithubException, RateLimitExceededException
import base64

from src.utils.logger import setup_logger
from src.config import settings

logger = setup_logger(__name__)


class RepoFetcher:
    """Fetch documentation files from GitHub repos without cloning."""
    
    # File extensions to index
    DOC_EXTENSIONS = {'.md', '.rst', '.txt', '.yaml', '.yml', '.json'}
    
    # Folders to skip
    SKIP_FOLDERS = {'node_modules', '.git', 'vendor', 'build', 'dist', '__pycache__', '.venv', 'venv'}
    
    def __init__(self, github_token: Optional[str] = None, cache_dir: Optional[str] = None):
        """
        Initialize GitHub API client.
        
        Args:
            github_token: GitHub personal access token
            cache_dir: Directory to store cached metadata
        """
        self.github_token = github_token or settings.github_token
        if not self.github_token:
            raise ValueError("GitHub token is required. Set GITHUB_TOKEN environment variable or pass it directly.")
        
        self.github = Github(self.github_token)
        self.cache_dir = Path(cache_dir or settings.cache.directory)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_enabled = settings.cache.enabled
        self.cache_ttl_hours = settings.cache.ttl_hours
        
        # Check rate limit on init
        try:
            rate_limit = self.github.get_rate_limit()
            reset_time = rate_limit.core.reset.strftime('%H:%M:%S')
            logger.info(f"GitHub API: {rate_limit.core.remaining} requests remaining (out of {rate_limit.core.limit}) | Resets at {reset_time}")
            if rate_limit.core.remaining < 100:
                logger.warning(f"Low rate limit: only {rate_limit.core.remaining} requests remaining")
        except Exception as e:
            logger.warning(f"Could not check rate limit: {e}")
    
    def fetch_repo_docs(
        self,
        repo_url: str,
        branch: str = "main",
        force_refresh: bool = False
    ) -> List[Dict]:
        """
        Fetch all documentation files from a repository.
        
        Args:
            repo_url: GitHub repo URL (e.g., "https://github.com/owner/repo")
            branch: Branch name to fetch from
            force_refresh: Ignore cache and fetch fresh data
        
        Returns:
            List of documents with metadata
        """
        # Parse repo owner and name
        repo_full_name = self._parse_repo_url(repo_url)
        logger.info(f"Fetching docs from {repo_full_name} (branch: {branch})")
        
        # Check cache
        if not force_refresh and self.cache_enabled:
            cached_docs = self._load_from_cache(repo_full_name, branch)
            if cached_docs:
                logger.info(f"Loaded {len(cached_docs)} docs from cache")
                return cached_docs
        
        try:
            # Get repository
            repo = self.github.get_repo(repo_full_name)
            
            # Fetch all doc files
            docs = self._fetch_files_recursive(repo, branch=branch)
            
            # Save to cache
            if self.cache_enabled:
                self._save_to_cache(repo_full_name, branch, docs)
            
            logger.info(f"Fetched {len(docs)} documentation files")
            return docs
            
        except RateLimitExceededException:
            logger.error("GitHub API rate limit exceeded")
            # Fall back to cache if available
            cached_docs = self._load_from_cache(repo_full_name, branch)
            if cached_docs:
                logger.info("Using cached data due to rate limit")
                return cached_docs
            return []
            
        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return []
    
    def _fetch_files_recursive(
        self,
        repo,
        path: str = "",
        branch: str = "main"
    ) -> List[Dict]:
        """Recursively fetch documentation files from repo."""
        docs = []
        
        try:
            contents = repo.get_contents(path, ref=branch)
            
            # Handle both single file and directory
            if not isinstance(contents, list):
                contents = [contents]
            
            for content in contents:
                # Handle rate limiting
                self._check_rate_limit()
                
                if content.type == "dir":
                    # Skip common non-doc folders
                    if content.name in self.SKIP_FOLDERS:
                        logger.debug(f"Skipping folder: {content.path}")
                        continue
                    
                    # Recursive call
                    docs.extend(
                        self._fetch_files_recursive(repo, content.path, branch)
                    )
                
                elif self._is_doc_file(content.name):
                    # Fetch file content
                    doc = self._fetch_file_content(repo, content, branch)
                    if doc:
                        docs.append(doc)
                        logger.debug(f"Fetched: {content.path}")
        
        except GithubException as e:
            logger.warning(f"Error fetching {path}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error fetching {path}: {e}")
        
        return docs
    
    def _fetch_file_content(self, repo, content, branch: str) -> Optional[Dict]:
        """Fetch individual file content with metadata."""
        try:
            # Decode content
            file_content = content.decoded_content.decode('utf-8')
            
            return {
                'repo_name': repo.full_name,
                'repo_url': repo.html_url,
                'branch': branch,
                'file_path': content.path,
                'file_name': content.name,
                'file_url': content.html_url,
                'content': file_content,
                'sha': content.sha,  # For change detection
                'size': content.size,
                'fetched_at': datetime.utcnow().isoformat()
            }
        
        except UnicodeDecodeError:
            logger.warning(f"Could not decode {content.path} (binary file?)")
            return None
        except Exception as e:
            logger.error(f"Error fetching content for {content.path}: {e}")
            return None
    
    def fetch_single_file(
        self,
        repo_name: str,
        file_path: str,
        branch: str = "main"
    ) -> Optional[Dict]:
        """
        Fetch a single file from repository.
        
        Args:
            repo_name: Repository full name (owner/repo)
            file_path: Path to file in repository
            branch: Branch name
        
        Returns:
            Document dictionary or None
        """
        try:
            repo = self.github.get_repo(repo_name)
            content = repo.get_contents(file_path, ref=branch)
            
            if content.type != "file":
                logger.warning(f"{file_path} is not a file")
                return None
            
            return self._fetch_file_content(repo, content, branch)
        
        except Exception as e:
            logger.error(f"Error fetching {repo_name}/{file_path}: {e}")
            return None
    
    def check_for_updates(
        self,
        repo_url: str,
        last_indexed_sha: str,
        branch: str = "main"
    ) -> List[str]:
        """
        Check which files changed since last indexing.
        
        Args:
            repo_url: GitHub repo URL
            last_indexed_sha: Last indexed commit SHA
            branch: Branch name
        
        Returns:
            List of changed file paths
        """
        repo_full_name = self._parse_repo_url(repo_url)
        
        try:
            repo = self.github.get_repo(repo_full_name)
            
            # Get commits since last index
            commits = repo.get_commits(sha=branch)
            
            changed_files = set()
            for commit in commits:
                if commit.sha == last_indexed_sha:
                    break
                
                # Get files changed in this commit
                for file in commit.files:
                    if self._is_doc_file(file.filename):
                        changed_files.add(file.filename)
            
            logger.info(f"Found {len(changed_files)} changed doc files")
            return list(changed_files)
        
        except Exception as e:
            logger.error(f"Error checking updates: {e}")
            return []
    
    def _is_doc_file(self, filename: str) -> bool:
        """Check if file is a documentation file."""
        return Path(filename).suffix.lower() in self.DOC_EXTENSIONS
    
    def _parse_repo_url(self, repo_url: str) -> str:
        """Parse GitHub URL to get owner/repo format."""
        # Handle both https://github.com/owner/repo and owner/repo
        if 'github.com' in repo_url:
            parts = repo_url.rstrip('/').split('/')
            return f"{parts[-2]}/{parts[-1]}"
        return repo_url
    
    def _check_rate_limit(self):
        """Check and handle GitHub API rate limits."""
        try:
            rate_limit = self.github.get_rate_limit()
            remaining = rate_limit.core.remaining
            
            if remaining < 100:
                reset_time = rate_limit.core.reset
                wait_seconds = (reset_time - datetime.utcnow()).total_seconds()
                
                if wait_seconds > 0:
                    logger.warning(f"Rate limit low ({remaining}). Waiting {wait_seconds:.0f}s")
                    time.sleep(min(wait_seconds, 300))  # Max 5 min wait
        except Exception as e:
            logger.warning(f"Could not check rate limit: {e}")
    
    def _cache_key(self, repo_name: str, branch: str) -> str:
        """Generate cache file key."""
        key = f"{repo_name.replace('/', '_')}_{branch}"
        return hashlib.md5(key.encode()).hexdigest()
    
    def _load_from_cache(self, repo_name: str, branch: str) -> Optional[List[Dict]]:
        """Load cached documentation."""
        cache_file = self.cache_dir / f"{self._cache_key(repo_name, branch)}.json"
        
        if not cache_file.exists():
            return None
        
        # Check cache age
        cache_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
        if cache_age > timedelta(hours=self.cache_ttl_hours):
            logger.info("Cache expired, fetching fresh data")
            return None
        
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            return None
    
    def _save_to_cache(self, repo_name: str, branch: str, docs: List[Dict]):
        """Save documentation to cache."""
        cache_file = self.cache_dir / f"{self._cache_key(repo_name, branch)}.json"
        
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(docs, f, indent=2, default=str)
            logger.debug(f"Saved {len(docs)} docs to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def get_rate_limit_status(self) -> Dict:
        """Get current GitHub API rate limit status."""
        try:
            rate_limit = self.github.get_rate_limit()
            return {
                'remaining': rate_limit.core.remaining,
                'limit': rate_limit.core.limit,
                'reset_at': rate_limit.core.reset.isoformat()
            }
        except Exception as e:
            logger.error(f"Error getting rate limit: {e}")
            return {'error': str(e)}
