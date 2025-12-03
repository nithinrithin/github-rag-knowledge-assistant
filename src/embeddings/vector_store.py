"""
FAISS vector store with JSON metadata storage.
Handles CRUD operations on vector index and associated metadata.
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import numpy as np
import faiss
from datetime import datetime

from src.utils.logger import setup_logger
from src.utils.observability import metrics_collector, track_time
from src.config import settings

logger = setup_logger(__name__)


class VectorStore:
    """FAISS-based vector store with metadata management."""
    
    def __init__(
        self,
        index_path: str = None,
        metadata_path: str = None,
        dimension: int = None
    ):
        """
        Initialize vector store.
        
        Args:
            index_path: Path to FAISS index file
            metadata_path: Path to metadata JSON file
            dimension: Embedding dimension
        """
        self.index_path = Path(index_path or settings.vector_store.index_path)
        self.metadata_path = Path(metadata_path or settings.vector_store.metadata_path)
        self.dimension = dimension or settings.embeddings.dimension
        
        # Create data directory if it doesn't exist
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize index
        self.index = None
        self.metadata = {}
        self.next_id = 0
        
        # Load existing index or create new
        if self.index_path.exists():
            self.load()
        else:
            self._create_new_index()
            logger.info("Created new FAISS index")
    
    def _create_new_index(self):
        """Create a new FAISS index."""
        # Using IndexFlatL2 (exact search with L2 distance)
        self.index = faiss.IndexFlatL2(self.dimension)
        self.metadata = {}
        self.next_id = 0
        logger.info(f"Initialized new FAISS index (dimension: {self.dimension})")
    
    def add_documents(
        self,
        embeddings: np.ndarray,
        texts: List[str],
        metadatas: List[Dict]
    ) -> List[int]:
        """
        Add documents to the vector store.
        
        Args:
            embeddings: Numpy array of embeddings (shape: [n, dimension])
            texts: List of text content
            metadatas: List of metadata dictionaries
        
        Returns:
            List of assigned document IDs
        """
        if len(embeddings) != len(texts) or len(embeddings) != len(metadatas):
            raise ValueError("Embeddings, texts, and metadatas must have same length")
        
        if len(embeddings) == 0:
            logger.warning("No documents to add")
            return []
        
        try:
            # Ensure embeddings are float32
            embeddings = embeddings.astype('float32')
            
            # Add to FAISS index
            self.index.add(embeddings)
            
            # Store metadata with assigned IDs
            doc_ids = []
            for i, (text, metadata) in enumerate(zip(texts, metadatas)):
                doc_id = self.next_id
                self.metadata[doc_id] = {
                    'text': text,
                    'metadata': metadata,
                    'indexed_at': datetime.utcnow().isoformat()
                }
                doc_ids.append(doc_id)
                self.next_id += 1
            
            # Update metrics
            metrics_collector.update_document_count(len(self.metadata))
            
            logger.info(f"Added {len(doc_ids)} documents to vector store")
            
            # Save to disk
            self.save()
            
            return doc_ids
        
        except Exception as e:
            logger.error(f"Error adding documents: {e}")
            raise
    
    @track_time(metrics_collector.track_search_time)
    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        filters: Dict = None
    ) -> List[Dict]:
        """
        Search for similar documents.
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return
            filters: Optional metadata filters (e.g., {'repo': 'owner/repo'})
        
        Returns:
            List of search results with scores and metadata
        """
        if self.index.ntotal == 0:
            logger.warning("Index is empty")
            return []
        
        try:
            # Ensure query is 2D array
            if query_embedding.ndim == 1:
                query_embedding = query_embedding.reshape(1, -1)
            
            query_embedding = query_embedding.astype('float32')
            
            # Search in FAISS (returns distances and indices)
            # Retrieve more results if we need to filter
            search_k = top_k * 3 if filters else top_k
            search_k = min(search_k, self.index.ntotal)
            
            distances, indices = self.index.search(query_embedding, search_k)
            
            # Convert to list of results
            results = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1:  # FAISS returns -1 for invalid indices
                    continue
                
                if idx not in self.metadata:
                    logger.warning(f"Index {idx} not found in metadata")
                    continue
                
                doc_data = self.metadata[idx]
                
                # Apply filters if provided
                if filters and not self._matches_filters(doc_data['metadata'], filters):
                    continue
                
                results.append({
                    'id': int(idx),
                    'text': doc_data['text'],
                    'metadata': doc_data['metadata'],
                    'score': float(dist),
                    'similarity': 1.0 / (1.0 + float(dist))  # Convert distance to similarity
                })
                
                if len(results) >= top_k:
                    break
            
            logger.debug(f"Found {len(results)} results for query")
            
            return results
        
        except Exception as e:
            logger.error(f"Error searching: {e}")
            raise
    
    def _matches_filters(self, metadata: Dict, filters: Dict) -> bool:
        """Check if metadata matches all filters."""
        for key, value in filters.items():
            if key not in metadata or metadata[key] != value:
                return False
        return True
    
    def delete_documents(self, doc_ids: List[int]) -> int:
        """
        Delete documents by IDs.
        
        Note: FAISS doesn't support deletion, so we remove from metadata
        and rebuild index.
        
        Args:
            doc_ids: List of document IDs to delete
        
        Returns:
            Number of documents deleted
        """
        if not doc_ids:
            return 0
        
        try:
            # Remove from metadata
            deleted_count = 0
            for doc_id in doc_ids:
                if doc_id in self.metadata:
                    del self.metadata[doc_id]
                    deleted_count += 1
            
            if deleted_count > 0:
                # Rebuild index without deleted documents
                self._rebuild_index()
                logger.info(f"Deleted {deleted_count} documents")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"Error deleting documents: {e}")
            raise
    
    def _rebuild_index(self):
        """Rebuild FAISS index from metadata."""
        logger.info("Rebuilding FAISS index...")
        
        # This is a simplified rebuild - in production, you'd want to re-embed
        # For now, this is a placeholder that warns users
        logger.warning(
            "FAISS doesn't support deletion. "
            "To truly delete, you need to reindex the documents."
        )
        
        # Update metrics
        metrics_collector.update_document_count(len(self.metadata))
    
    def find_by_file(self, repo_name: str, file_path: str) -> List[int]:
        """
        Find all document IDs for a specific file.
        
        Args:
            repo_name: Repository name (owner/repo)
            file_path: File path in repository
        
        Returns:
            List of document IDs
        """
        doc_ids = []
        for doc_id, doc_data in self.metadata.items():
            metadata = doc_data.get('metadata', {})
            if (metadata.get('repo_name') == repo_name and 
                metadata.get('file_path') == file_path):
                doc_ids.append(doc_id)
        
        return doc_ids
    
    def get_indexed_repos(self) -> List[Dict]:
        """
        Get list of all indexed repositories with stats.
        
        Returns:
            List of repository information dictionaries
        """
        repos = {}
        
        for doc_id, doc_data in self.metadata.items():
            metadata = doc_data.get('metadata', {})
            repo_name = metadata.get('repo_name', 'unknown')
            
            if repo_name not in repos:
                repos[repo_name] = {
                    'name': repo_name,
                    'url': metadata.get('repo_url', ''),
                    'document_count': 0,
                    'files': set(),
                    'last_indexed': metadata.get('fetched_at', '')
                }
            
            repos[repo_name]['document_count'] += 1
            repos[repo_name]['files'].add(metadata.get('file_path', ''))
            
            # Update last_indexed if newer
            current_time = repos[repo_name].get('last_indexed', '')
            new_time = metadata.get('fetched_at', '')
            if new_time > current_time:
                repos[repo_name]['last_indexed'] = new_time
        
        # Convert sets to counts
        repo_list = []
        for repo_data in repos.values():
            repo_data['file_count'] = len(repo_data['files'])
            del repo_data['files']
            repo_list.append(repo_data)
        
        return sorted(repo_list, key=lambda x: x['document_count'], reverse=True)
    
    def get_stats(self) -> Dict:
        """
        Get vector store statistics.
        
        Returns:
            Statistics dictionary
        """
        repos = self.get_indexed_repos()
        
        return {
            'total_documents': len(self.metadata),
            'total_repos': len(repos),
            'index_size': self.index.ntotal if self.index else 0,
            'dimension': self.dimension,
            'index_type': type(self.index).__name__ if self.index else None,
            'index_file_size_mb': self._get_file_size_mb(self.index_path),
            'metadata_file_size_mb': self._get_file_size_mb(self.metadata_path),
            'last_updated': datetime.utcnow().isoformat()
        }
    
    def _get_file_size_mb(self, file_path: Path) -> float:
        """Get file size in MB."""
        if file_path.exists():
            return file_path.stat().st_size / (1024 * 1024)
        return 0.0
    
    def save(self):
        """Save index and metadata to disk."""
        try:
            # Save FAISS index
            faiss.write_index(self.index, str(self.index_path))
            
            # Save metadata
            with open(self.metadata_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'next_id': self.next_id,
                    'metadata': self.metadata
                }, f, indent=2, default=str)
            
            logger.debug(f"Saved index to {self.index_path}")
        
        except Exception as e:
            logger.error(f"Error saving vector store: {e}")
            raise
    
    def load(self):
        """Load index and metadata from disk."""
        try:
            # Load FAISS index
            self.index = faiss.read_index(str(self.index_path))
            
            # Load metadata
            if self.metadata_path.exists():
                with open(self.metadata_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.next_id = data.get('next_id', 0)
                    self.metadata = {int(k): v for k, v in data.get('metadata', {}).items()}
            
            # Update metrics
            metrics_collector.update_document_count(len(self.metadata))
            
            logger.info(
                f"Loaded index: {self.index.ntotal} vectors, "
                f"{len(self.metadata)} metadata entries"
            )
        
        except Exception as e:
            logger.error(f"Error loading vector store: {e}")
            raise
    
    def clear(self):
        """Clear all data from vector store."""
        self._create_new_index()
        self.save()
        logger.info("Cleared vector store")
