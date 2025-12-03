"""
Dependency injection for FastAPI routes.
"""
from typing import Optional
from functools import lru_cache

from ..config import load_config, Settings
from ..embeddings.embedder import Embedder
from ..embeddings.vector_store import VectorStore
from ..rag.retriever import Retriever
from ..rag.qa_pipeline import QAPipeline
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

# Global instances (initialized once)
_embedder: Optional[Embedder] = None
_vector_store: Optional[VectorStore] = None
_retriever: Optional[Retriever] = None
_qa_pipeline: Optional[QAPipeline] = None


@lru_cache()
def get_settings() -> Settings:
    """Get application settings (cached)."""
    return load_config()


async def get_embedder() -> Embedder:
    """Get or initialize the Embedder instance."""
    global _embedder
    if _embedder is None:
        settings = get_settings()
        logger.info(f"Initializing Embedder with model: {settings.embeddings.model}")
        _embedder = Embedder(model_name=settings.embeddings.model)
    return _embedder


async def get_vector_store() -> VectorStore:
    """Get or initialize the VectorStore instance."""
    global _vector_store
    if _vector_store is None:
        settings = get_settings()
        logger.info(f"Initializing VectorStore at: {settings.vector_store.index_path}")
        _vector_store = VectorStore(
            dimension=settings.embeddings.dimension,
            index_path=settings.vector_store.index_path
        )
        # Try to load existing index
        try:
            _vector_store.load()
            logger.info("Loaded existing vector store index")
        except (FileNotFoundError, RuntimeError) as e:
            logger.warning(f"No existing vector store found, starting fresh: {e}")
    return _vector_store


async def get_retriever() -> Retriever:
    """Get or initialize the Retriever instance."""
    global _retriever
    if _retriever is None:
        embedder = await get_embedder()
        vector_store = await get_vector_store()
        logger.info("Initializing Retriever")
        _retriever = Retriever(embedder=embedder, vector_store=vector_store)
    return _retriever


async def get_qa_pipeline() -> QAPipeline:
    """Get or initialize the QAPipeline instance."""
    global _qa_pipeline
    if _qa_pipeline is None:
        settings = get_settings()
        retriever = await get_retriever()
        logger.info(f"Initializing QAPipeline with model: {settings.llm.model}")
        _qa_pipeline = QAPipeline(
            retriever=retriever,
            model_name=settings.llm.model
        )
    return _qa_pipeline


async def initialize_all_dependencies():
    """
    Initialize all dependencies on application startup.
    This ensures models are loaded before handling requests.
    """
    logger.info("Initializing all dependencies...")
    await get_embedder()
    await get_vector_store()
    await get_retriever()
    await get_qa_pipeline()
    logger.info("All dependencies initialized successfully")


async def cleanup_dependencies():
    """
    Cleanup resources on application shutdown.
    """
    global _embedder, _vector_store, _retriever, _qa_pipeline
    
    logger.info("Cleaning up dependencies...")
    
    # Save vector store before shutdown
    if _vector_store is not None:
        try:
            _vector_store.save()
            logger.info("Vector store saved successfully")
        except Exception as e:
            logger.error(f"Error saving vector store: {e}")
    
    # Clear global instances
    _embedder = None
    _vector_store = None
    _retriever = None
    _qa_pipeline = None
    
    logger.info("Cleanup completed")
