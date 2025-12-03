"""
FastAPI main application for the RAG Knowledge Assistant.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from .api.routes import router as api_router
from .integrations.github_webhook import router as webhook_router
from .api.dependencies import initialize_all_dependencies, cleanup_dependencies
from .config import load_config
from .utils.logger import setup_logger

logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting RAG Knowledge Assistant API...")
    settings = load_config()
    logger.info(f"Loaded configuration for environment: {settings.environment}")
    
    try:
        # Initialize all dependencies (loads models)
        await initialize_all_dependencies()
        logger.info("Application startup completed successfully")
    except Exception as e:
        logger.error(f"Error during startup: {e}", exc_info=True)
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down RAG Knowledge Assistant API...")
    try:
        await cleanup_dependencies()
        logger.info("Application shutdown completed successfully")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}", exc_info=True)


# Create FastAPI app
settings = load_config()
app = FastAPI(
    title="RAG Git Knowledge Assistant",
    version="1.0.0",
    description="RAG-powered Knowledge Assistant for GitHub repositories",
    lifespan=lifespan
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "detail": str(exc),
            "status_code": 500
        }
    )


# Include API routes
app.include_router(api_router)
app.include_router(webhook_router)


# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "metrics": "/metrics"
    }


if __name__ == "__main__":
    import uvicorn
    
    # For development
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level="info"
    )
