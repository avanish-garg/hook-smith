import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.api.router import router as api_router
from app.db import database as db

# Setup logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handles backend startup and shutdown lifecycles."""
    # Startup: Initialize the active database (MongoDB with SQLite fallback)
    logger.info("Starting up FastAPI application...")
    mongo_active = await db.init_db()
    if mongo_active:
        logger.info("Application initialized with MongoDB storage.")
    else:
        logger.info("Application initialized with SQLite fallback storage.")
        
    yield
    
    # Shutdown: Clean connections
    logger.info("Shutting down FastAPI application...")
    await db.close_db()
    logger.info("Shutdown completed.")


# Initialize FastAPI App
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend API services for Lead Enrichment, Classification, and Persistence",
    lifespan=lifespan
)

# CORS configurations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", include_in_schema=False)
async def root_redirect():
    """Redirects the root route directly to the swagger interactive API docs."""
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    import uvicorn
    # Run server locally
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
