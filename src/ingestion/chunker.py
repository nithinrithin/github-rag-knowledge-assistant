"""
Text chunker using LangChain for semantic chunking.
"""

from typing import List, Dict, Any
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

from src.utils.logger import setup_logger
from src.config import settings

logger = setup_logger(__name__)


class Chunker:
    """Semantic text chunking using LangChain."""
    
    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None,
        separators: List[str] = None
    ):
        """
        Initialize chunker.
        
        Args:
            chunk_size: Size of each chunk in characters
            chunk_overlap: Overlap between chunks
            separators: List of separators for splitting (in priority order)
        """
        self.chunk_size = chunk_size or settings.chunking.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunking.chunk_overlap
        self.separators = separators or settings.chunking.separators
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=self.separators,
            length_function=len,
            is_separator_regex=False
        )
        
        logger.info(
            f"Initialized chunker: size={self.chunk_size}, "
            f"overlap={self.chunk_overlap}"
        )
    
    def chunk_document(
        self,
        content: str,
        metadata: Dict[str, Any]
    ) -> List[Document]:
        """
        Chunk a document into smaller pieces.
        
        Args:
            content: Document content
            metadata: Document metadata (repo, file_path, etc.)
        
        Returns:
            List of LangChain Document objects with chunks
        """
        if not content or not content.strip():
            logger.warning("Empty content provided for chunking")
            return []
        
        try:
            # Create a single document
            doc = Document(page_content=content, metadata=metadata.copy())
            
            # Split into chunks
            chunks = self.text_splitter.split_documents([doc])
            
            # Add chunk_id to metadata
            for idx, chunk in enumerate(chunks):
                chunk.metadata['chunk_id'] = idx
                chunk.metadata['total_chunks'] = len(chunks)
            
            logger.debug(
                f"Chunked {metadata.get('file_path', 'document')} "
                f"into {len(chunks)} chunks"
            )
            
            return chunks
        
        except Exception as e:
            logger.error(f"Error chunking document: {e}")
            return []
    
    def chunk_documents(
        self,
        documents: List[Dict[str, Any]]
    ) -> List[Document]:
        """
        Chunk multiple documents.
        
        Args:
            documents: List of document dictionaries with 'content' and metadata
        
        Returns:
            List of chunked LangChain Documents
        """
        all_chunks = []
        
        for doc in documents:
            content = doc.get('content', '')
            metadata = {k: v for k, v in doc.items() if k != 'content'}
            
            chunks = self.chunk_document(content, metadata)
            all_chunks.extend(chunks)
        
        logger.info(f"Chunked {len(documents)} documents into {len(all_chunks)} chunks")
        
        return all_chunks
    
    def chunk_text(
        self,
        text: str,
        metadata: Dict[str, Any] = None
    ) -> List[str]:
        """
        Chunk raw text and return just the text content.
        
        Args:
            text: Text to chunk
            metadata: Optional metadata
        
        Returns:
            List of text chunks
        """
        metadata = metadata or {}
        chunks = self.chunk_document(text, metadata)
        return [chunk.page_content for chunk in chunks]
