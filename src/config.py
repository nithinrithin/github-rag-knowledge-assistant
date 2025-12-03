"""Configuration management using Pydantic."""

import os
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings
import yaml


class RepositorySource(BaseSettings):
    """Repository source configuration."""
    url: str
    branch: str = "main"
    enabled: bool = True


class ChunkingConfig(BaseSettings):
    """Chunking configuration."""
    chunk_size: int = 1000
    chunk_overlap: int = 200
    separators: List[str] = ["\n\n", "\n", " ", ""]


class EmbeddingsConfig(BaseSettings):
    """Embeddings configuration."""
    provider: str = "huggingface"
    model: str = "sentence-transformers/all-mpnet-base-v2"
    dimension: int = 768
    batch_size: int = 32


class VectorStoreConfig(BaseSettings):
    """Vector store configuration."""
    type: str = "faiss"
    index_path: str = "./data/faiss_index.bin"
    metadata_path: str = "./data/metadata.json"
    index_type: str = "IndexFlatL2"


class LLMConfig(BaseSettings):
    """LLM configuration."""
    provider: str = "gpt4all"
    model: str = "mistral-7b-openorca.Q4_0.gguf"
    temperature: float = 0.7
    max_tokens: int = 500
    top_k_results: int = 5


class APIConfig(BaseSettings):
    """API configuration."""
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: List[str] = ["http://localhost:8501", "*"]
    rate_limit: int = 100


class ObservabilityConfig(BaseSettings):
    """Observability configuration."""
    enable_metrics: bool = True
    metrics_port: int = 9090
    log_level: str = "INFO"
    log_format: str = "json"
    log_queries: bool = True


class CacheConfig(BaseSettings):
    """Cache configuration."""
    enabled: bool = True
    ttl_hours: int = 24
    directory: str = "./data/cache"


class Settings(BaseSettings):
    """Main application settings."""
    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    
    # GitHub
    github_token: str = Field(default="", env="GITHUB_TOKEN")
    webhook_secret: str = Field(default="", env="WEBHOOK_SECRET")
    
    # API Keys
    api_keys: str = Field(default="", env="API_KEYS")
    
    # Config from YAML
    repositories: dict = {}
    chunking: ChunkingConfig = ChunkingConfig()
    embeddings: EmbeddingsConfig = EmbeddingsConfig()
    vector_store: VectorStoreConfig = VectorStoreConfig()
    llm: LLMConfig = LLMConfig()
    api: APIConfig = APIConfig()
    observability: ObservabilityConfig = ObservabilityConfig()
    cache: CacheConfig = CacheConfig()
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
    
    @property
    def api_keys_list(self) -> List[str]:
        """Parse comma-separated API keys."""
        if not self.api_keys:
            return []
        return [key.strip() for key in self.api_keys.split(",") if key.strip()]
    
    @property
    def github_repos(self) -> List[str]:
        """Get list of enabled repository URLs."""
        repos = []
        for source in self.repositories.get("sources", []):
            if source.get("enabled", True):
                repos.append(source.get("url"))
        return repos


def load_config(config_path: str = "config.yaml") -> Settings:
    """
    Load configuration from YAML file and environment variables.
    
    Args:
        config_path: Path to YAML configuration file
    
    Returns:
        Settings object with loaded configuration
    """
    # Load YAML config
    config_data = {}
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f) or {}
    
    # Create settings with YAML data
    settings = Settings(
        repositories=config_data.get('repositories', {}),
        chunking=ChunkingConfig(**config_data.get('chunking', {})),
        embeddings=EmbeddingsConfig(**config_data.get('embeddings', {})),
        vector_store=VectorStoreConfig(**config_data.get('vector_store', {})),
        llm=LLMConfig(**config_data.get('llm', {})),
        api=APIConfig(**config_data.get('api', {})),
        observability=ObservabilityConfig(**config_data.get('observability', {})),
        cache=CacheConfig(**config_data.get('cache', {}))
    )
    
    return settings


# Global settings instance
settings = load_config()
