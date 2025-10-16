from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.db.session import engine, create_db_and_tables
from app.api.v1.endpoints import auth
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# CORS for Next.js (adjust origins for prod)
origins = [
    "http://localhost:3000",  # Dev
    "https://yourdomain.com",  # Prod
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create tables if needed
    await create_db_and_tables()
    logger.info("Database tables created/initialized")
    yield
    # Shutdown: Optional cleanup
    logger.info("App shutdown")

app = FastAPI(
    title="Waitlist API",
    description="API for Google OAuth waitlist signup/login",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS", "PUT", "DELETE"],  # Explicit for /me (GET) and preflight
    allow_headers=["*", "Authorization", "Content-Type"],
)

app.include_router(auth.router, prefix="/api/v1", tags=["auth"])

@app.get("/health")
async def health_check():
    return {"status": "healthy"}