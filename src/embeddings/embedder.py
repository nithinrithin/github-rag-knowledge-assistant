"""
Embedder using sentence-transformers (HuggingFace).
Supports batch processing for efficiency.
"""

import numpy as np
from typing import List, Union
from sentence_transformers import SentenceTransformer

from src.utils.logger import setup_logger
from src.utils.observability import metrics_collector, track_time
from src.config import settings

logger = setup_logger(__name__)


class Embedder:
    """Generate embeddings using sentence-transformers."""
    
    def __init__(self, model_name: str = None, batch_size: int = None):
        """
        Initialize embedder.
        
        Args:
            model_name: Name of sentence-transformers model
            batch_size: Batch size for encoding
        """
        self.model_name = model_name or settings.embeddings.model
        self.batch_size = batch_size or settings.embeddings.batch_size
        self.dimension = settings.embeddings.dimension
        
        logger.info(f"Loading embedding model: {self.model_name}")
        
        try:
            self.model = SentenceTransformer(self.model_name)
            logger.info(f"Model loaded successfully. Embedding dimension: {self.dimension}")
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise
    
    @track_time(metrics_collector.track_embedding_time)
    def embed_documents(self, texts: List[str]) -> np.ndarray:
        """
        Generate embeddings for multiple documents.
        
        Args:
            texts: List of text strings to embed
        
        Returns:
            Numpy array of embeddings (shape: [n_texts, embedding_dim])
        """
        if not texts:
            logger.warning("Empty texts list provided")
            return np.array([])
        
        try:
            logger.debug(f"Embedding {len(texts)} documents in batches of {self.batch_size}")
            
            embeddings = self.model.encode(
                texts,
                batch_size=self.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True
            )
            
            logger.debug(f"Generated embeddings shape: {embeddings.shape}")
            
            return embeddings
        
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise
    
    def embed_query(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single query.
        
        Args:
            text: Query text
        
        Returns:
            Numpy array embedding (shape: [embedding_dim])
        """
        if not text or not text.strip():
            logger.warning("Empty query text provided")
            return np.array([])
        
        try:
            embedding = self.model.encode(
                text,
                convert_to_numpy=True
            )
            
            return embedding
        
        except Exception as e:
            logger.error(f"Error embedding query: {e}")
            raise
    
    def get_dimension(self) -> int:
        """Get embedding dimension."""
        return self.dimension
    
    def get_model_name(self) -> str:
        """Get model name."""
        return self.model_name
