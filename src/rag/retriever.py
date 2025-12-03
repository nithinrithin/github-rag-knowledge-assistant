"""
Retriever for semantic search.
"""

from typing import List, Dict, Optional
import numpy as np

from src.embeddings.embedder import Embedder
from src.embeddings.vector_store import VectorStore
from src.utils.logger import setup_logger
from src.config import settings

logger = setup_logger(__name__)


class Retriever:
    """Semantic search retriever."""
    
    def __init__(
        self,
        embedder: Embedder = None,
        vector_store: VectorStore = None
    ):
        """
        Initialize retriever.
        
        Args:
            embedder: Embedder instance
            vector_store: VectorStore instance
        """
        self.embedder = embedder or Embedder()
        self.vector_store = vector_store or VectorStore()
        self.top_k = settings.llm.top_k_results
        
        logger.info("Initialized retriever")
    
    def retrieve(
        self,
        query: str,
        top_k: int = None,
        filters: Dict = None,
        min_score: float = 0.0
    ) -> List[Dict]:
        """
        Retrieve relevant documents for a query.
        
        Args:
            query: Query string
            top_k: Number of results to return
            filters: Optional metadata filters
            min_score: Minimum similarity score threshold
        
        Returns:
            List of relevant documents with scores
        """
        if not query or not query.strip():
            logger.warning("Empty query provided")
            return []
        
        top_k = top_k or self.top_k
        
        try:
            # Embed query
            logger.debug(f"Embedding query: {query[:100]}...")
            query_embedding = self.embedder.embed_query(query)
            
            # Search vector store
            results = self.vector_store.search(
                query_embedding=query_embedding,
                top_k=top_k,
                filters=filters
            )
            
            # Filter by minimum score
            if min_score > 0:
                results = [r for r in results if r['similarity'] >= min_score]
            
            logger.info(f"Retrieved {len(results)} documents for query")
            
            return results
        
        except Exception as e:
            logger.error(f"Error retrieving documents: {e}")
            return []
    
    def search(
        self,
        query: str,
        top_k: int = None,
        filters: Dict = None,
        min_score: float = 0.0
    ) -> List[Dict]:
        """
        Synchronous wrapper for retrieve method.
        
        Args:
            query: Query string
            top_k: Number of results to return
            filters: Optional metadata filters
            min_score: Minimum similarity score threshold
        
        Returns:
            List of relevant documents with scores
        """
        import asyncio
        return asyncio.run(self.retrieve(query, top_k, filters, min_score))
