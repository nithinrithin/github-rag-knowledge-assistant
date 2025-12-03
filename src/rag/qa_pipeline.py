"""
QA Pipeline using GPT4All for answer generation.
"""

import time
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Optional
from gpt4all import GPT4All

from src.rag.retriever import Retriever
from src.utils.logger import setup_logger
from src.utils.observability import metrics_collector, track_time
from src.config import settings

logger = setup_logger(__name__)

# Thread pool for blocking operations
_executor = ThreadPoolExecutor(max_workers=4)


class QAPipeline:
    """RAG pipeline for question answering."""
    
    def __init__(
        self,
        retriever: Retriever = None,
        model_name: str = None
    ):
        """
        Initialize QA pipeline.
        
        Args:
            retriever: Retriever instance
            model_name: GPT4All model name
        """
        self.retriever = retriever or Retriever()
        self.model_name = model_name or settings.llm.model
        self.temperature = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens
        self.top_k = settings.llm.top_k_results
        
        logger.info(f"Loading GPT4All model: {self.model_name}")
        logger.info("This may take a few minutes on first run...")
        
        try:
            self.llm = GPT4All(self.model_name)
            logger.info("GPT4All model loaded successfully")
        except Exception as e:
            logger.error(f"Error loading GPT4All model: {e}")
            logger.error(
                "Make sure the model file exists. "
                "GPT4All will download it automatically on first use."
            )
            raise
    
    async def ask(
        self,
        query: str,
        top_k: int = None,
        repo_filter: str = None
    ) -> Dict:
        """
        Ask a question and get an answer with citations.
        
        Args:
            query: User question
            top_k: Number of documents to retrieve
            repo_filter: Optional repository filter
        
        Returns:
            Dictionary with answer, sources, and metadata
        """
        start_time = time.time()
        
        if not query or not query.strip():
            return {
                'answer': 'Please provide a valid question.',
                'sources': [],
                'latency_ms': 0
            }
        
        try:
            # Build filters
            filters = {}
            if repo_filter:
                filters['repo_name'] = repo_filter
            
            # Retrieve relevant documents (run in thread pool to avoid blocking)
            logger.info(f"Processing query: {query[:100]}...")
            loop = asyncio.get_event_loop()
            docs = await loop.run_in_executor(
                _executor,
                self.retriever.retrieve,
                query,
                top_k or self.top_k,
                filters if filters else None
            )
            
            if not docs:
                return {
                    'answer': "I couldn't find any relevant information in the documentation to answer your question.",
                    'sources': [],
                    'latency_ms': int((time.time() - start_time) * 1000)
                }
            
            # Build context from retrieved documents
            context = self._build_context(docs)
            
            # Generate answer with LLM (run in thread pool to avoid blocking)
            answer = await loop.run_in_executor(
                _executor,
                self._generate_answer,
                query,
                context
            )
            
            # Format sources
            sources = self._format_sources(docs)
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            # Track metrics
            metrics_collector.track_query('ask', 'success')
            
            logger.info(f"Query processed in {latency_ms}ms")
            
            return {
                'answer': answer,
                'sources': sources,
                'latency_ms': latency_ms,
                'model': self.model_name
            }
        
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            metrics_collector.track_query('ask', 'error')
            
            return {
                'answer': f'An error occurred while processing your question: {str(e)}',
                'sources': [],
                'latency_ms': int((time.time() - start_time) * 1000),
                'error': str(e)
            }
    
    def _build_context(self, docs: List[Dict]) -> str:
        """Build context string from retrieved documents."""
        context_parts = []
        
        for idx, doc in enumerate(docs, 1):
            metadata = doc.get('metadata', {})
            repo = metadata.get('repo_name', 'Unknown')
            file_path = metadata.get('file_path', 'Unknown')
            text = doc.get('text', '')
            
            context_parts.append(
                f"[Source {idx}] From {repo}/{file_path}:\n{text}\n"
            )
        
        return "\n".join(context_parts)
    
    @track_time(metrics_collector.track_llm_time)
    def _generate_answer(self, query: str, context: str) -> str:
        """
        Generate answer using GPT4All.
        
        Args:
            query: User question
            context: Context from retrieved documents
        
        Returns:
            Generated answer
        """
        # Build prompt
        prompt = self._build_prompt(query, context)
        
        try:
            logger.debug("Generating answer with GPT4All...")
            
            # Generate with GPT4All
            # Note: GPT4All generate is synchronous
            answer = self.llm.generate(
                prompt=prompt,
                max_tokens=self.max_tokens,
                temp=self.temperature
            )
            
            # Clean up answer
            answer = answer.strip()
            
            logger.info(f"LLM Response: {answer}")
            
            return answer
        
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return f"Error generating answer: {str(e)}"
    
    def _build_prompt(self, query: str, context: str) -> str:
        """Build prompt for LLM."""
        # Old detailed prompt (commented for reference):
        # prompt = f"""You are a technical documentation assistant. Answer the question based ONLY on the provided context from repository documentation.
        # 
        # Context from documentation:
        # {context}
        # 
        # Question: {query}
        # 
        # Instructions:
        # - Answer the question using ONLY the information from the context above
        # - Cite sources by mentioning the repository and file name
        # - If the context doesn't contain enough information to answer, say "I don't have enough information in the documentation to answer this question."
        # - Be concise and technical
        # - Use markdown formatting for better readability
        # 
        # Answer:"""
        
        # Shorter prompt for concise answers:
        prompt = f"""Based on the context below, answer the question in 2-3 sentences.

Context:
{context}

Question: {query}

Answer (be brief):"""
        
        return prompt
    
    def _format_sources(self, docs: List[Dict]) -> List[Dict]:
        """Format source documents for response."""
        sources = []
        
        for doc in docs:
            metadata = doc.get('metadata', {})
            sources.append({
                'repo': metadata.get('repo_name', 'Unknown'),
                'file': metadata.get('file_path', 'Unknown'),
                'url': metadata.get('file_url', ''),
                'score': float(doc.get('similarity', 0.0)),
                'content': doc.get('text', '')[:500] + '...'  # Truncate for response size
            })
        
        return sources
