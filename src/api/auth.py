"""
API key authentication middleware for FastAPI.
"""
from typing import Optional, List
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader

from ..config import load_config
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

# API Key header
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_api_keys() -> List[str]:
    """Get list of valid API keys from configuration."""
    settings = load_config()
    
    # Parse comma-separated API keys
    if settings.api_keys:
        keys = [key.strip() for key in settings.api_keys.split(',') if key.strip()]
        return keys
    
    logger.warning("No API keys configured! Authentication is disabled.")
    return []


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """
    Verify API key from request header.
    
    Args:
        api_key: API key from X-API-Key header
        
    Returns:
        The validated API key
        
    Raises:
        HTTPException: If API key is missing or invalid
    """
    valid_keys = get_api_keys()
    
    # If no keys configured, allow all requests (development mode)
    if not valid_keys:
        logger.debug("No API keys configured - allowing request")
        return "no-auth-configured"
    
    # Check if API key provided
    if not api_key:
        logger.warning("Request without API key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is required. Provide it in the X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"}
        )
    
    # Validate API key
    if api_key not in valid_keys:
        logger.warning(f"Invalid API key attempted: {api_key[:8]}...")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key"
        )
    
    logger.debug(f"API key validated: {api_key[:8]}...")
    return api_key


# Optional: Rate limiting decorator (simple in-memory implementation)
from collections import defaultdict
from datetime import datetime, timedelta
import asyncio

# Simple rate limiter storage: api_key -> (count, window_start)
_rate_limit_storage = defaultdict(lambda: {"count": 0, "window_start": datetime.now()})
_rate_limit_lock = asyncio.Lock()


async def check_rate_limit(
    api_key: str,
    max_requests: int = 100,
    window_minutes: int = 1
) -> None:
    """
    Simple in-memory rate limiting.
    
    Args:
        api_key: The API key to check
        max_requests: Maximum requests allowed in the time window
        window_minutes: Time window in minutes
        
    Raises:
        HTTPException: If rate limit exceeded
    """
    async with _rate_limit_lock:
        now = datetime.now()
        key_data = _rate_limit_storage[api_key]
        
        # Check if we need to reset the window
        window_duration = timedelta(minutes=window_minutes)
        if now - key_data["window_start"] > window_duration:
            key_data["count"] = 0
            key_data["window_start"] = now
        
        # Increment counter
        key_data["count"] += 1
        
        # Check if limit exceeded
        if key_data["count"] > max_requests:
            logger.warning(
                f"Rate limit exceeded for API key {api_key[:8]}... "
                f"({key_data['count']}/{max_requests} requests in {window_minutes}min)"
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Max {max_requests} requests per {window_minutes} minute(s)."
            )
        
        logger.debug(
            f"Rate limit check passed for {api_key[:8]}... "
            f"({key_data['count']}/{max_requests})"
        )


# Dependency for protected endpoints
async def require_api_key(api_key: str = Security(verify_api_key)) -> str:
    """
    Dependency that enforces API key authentication and rate limiting.
    
    Usage in routes:
        @router.get("/protected", dependencies=[Depends(require_api_key)])
        async def protected_endpoint():
            ...
    """
    # Check rate limit
    settings = load_config()
    if settings.api.rate_limit > 0:
        await check_rate_limit(
            api_key,
            max_requests=settings.api.rate_limit,
            window_minutes=1
        )
    
    return api_key
