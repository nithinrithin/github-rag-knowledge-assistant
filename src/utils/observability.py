"""Prometheus metrics and observability."""

from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from functools import wraps
import time
from typing import Callable
from src.config import settings


# Metrics definitions
query_counter = Counter(
    'rag_queries_total',
    'Total number of queries processed',
    ['endpoint', 'status']
)

query_latency = Histogram(
    'rag_query_duration_seconds',
    'Query processing latency in seconds',
    ['endpoint']
)

token_usage = Counter(
    'rag_tokens_total',
    'Total tokens used',
    ['type']  # input, output
)

embedding_latency = Histogram(
    'rag_embedding_duration_seconds',
    'Embedding generation latency'
)

vector_search_latency = Histogram(
    'rag_vector_search_duration_seconds',
    'Vector search latency'
)

llm_generation_latency = Histogram(
    'rag_llm_generation_duration_seconds',
    'LLM generation latency'
)

indexed_documents = Gauge(
    'rag_indexed_documents_total',
    'Total number of indexed documents'
)

indexed_repos = Gauge(
    'rag_indexed_repos_total',
    'Total number of indexed repositories'
)

cache_hits = Counter(
    'rag_cache_hits_total',
    'Total cache hits'
)

cache_misses = Counter(
    'rag_cache_misses_total',
    'Total cache misses'
)

webhook_events = Counter(
    'rag_webhook_events_total',
    'Total webhook events received',
    ['event_type', 'status']
)


class MetricsCollector:
    """Centralized metrics collection."""
    
    def __init__(self):
        self.enabled = settings.observability.enable_metrics
    
    def track_query(self, endpoint: str, status: str = "success"):
        """Track query metrics."""
        if self.enabled:
            query_counter.labels(endpoint=endpoint, status=status).inc()
    
    def track_tokens(self, input_tokens: int = 0, output_tokens: int = 0):
        """Track token usage."""
        if self.enabled:
            if input_tokens:
                token_usage.labels(type="input").inc(input_tokens)
            if output_tokens:
                token_usage.labels(type="output").inc(output_tokens)
    
    def track_embedding_time(self, duration: float):
        """Track embedding generation time."""
        if self.enabled:
            embedding_latency.observe(duration)
    
    def track_search_time(self, duration: float):
        """Track vector search time."""
        if self.enabled:
            vector_search_latency.observe(duration)
    
    def track_llm_time(self, duration: float):
        """Track LLM generation time."""
        if self.enabled:
            llm_generation_latency.observe(duration)
    
    def update_document_count(self, count: int):
        """Update indexed documents gauge."""
        if self.enabled:
            indexed_documents.set(count)
    
    def update_repo_count(self, count: int):
        """Update indexed repos gauge."""
        if self.enabled:
            indexed_repos.set(count)
    
    def track_cache_hit(self):
        """Track cache hit."""
        if self.enabled:
            cache_hits.inc()
    
    def track_cache_miss(self):
        """Track cache miss."""
        if self.enabled:
            cache_misses.inc()
    
    def track_webhook(self, event_type: str, status: str = "success"):
        """Track webhook event."""
        if self.enabled:
            webhook_events.labels(event_type=event_type, status=status).inc()
    
    def track_query_success(self):
        """Track successful query."""
        self.track_query("ask", "success")
    
    def track_query_error(self):
        """Track failed query."""
        self.track_query("ask", "error")
    
    def track_latency(self, endpoint: str, duration_ms: float):
        """Track query latency."""
        if self.enabled:
            query_latency.labels(endpoint=endpoint).observe(duration_ms / 1000.0)


def track_time(metric_func: Callable):
    """Decorator to track execution time."""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start_time
                metric_func(duration)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start_time
                metric_func(duration)
        
        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator


# Global metrics collector
metrics_collector = MetricsCollector()
