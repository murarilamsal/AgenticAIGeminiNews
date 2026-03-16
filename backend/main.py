"""
main.py
FastAPI application entry point.
Initialises the database, starts APScheduler, and registers all routes.
"""

import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from backend.database import init_db
from backend.routes.posts import router as posts_router

load_dotenv()
logging.basicConfig(
    level  = logging.INFO,
    format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

SCHEDULE_MINUTES = int(os.getenv("SCHEDULE_INTERVAL_MINUTES", "30"))
ENVIRONMENT      = os.getenv("ENVIRONMENT", "development")
FRONTEND_URL     = os.getenv("FRONTEND_URL", "*")

scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup → run agent immediately + start scheduler. Shutdown → stop scheduler."""
    logger.info("Starting Political Blog AI (Gemini + News)...")
    init_db()
    logger.info("Database ready.")

    from agent.agent_runner import run_agent

    # Schedule recurring runs
    scheduler.add_job(
        run_agent,
        trigger        = "interval",
        minutes        = SCHEDULE_MINUTES,
        id             = "news_agent_job",
        name           = "Political News Blog Agent",
        replace_existing = True,
    )
    scheduler.start()
    logger.info(f"Scheduler started — agent runs every {SCHEDULE_MINUTES} min.")

    # Run once immediately so there are posts on first boot
    logger.info("Running agent on startup...")
    try:
        run_agent()
    except Exception as e:
        logger.error(f"Startup agent run failed: {e}")

    yield  # app is live here

    scheduler.shutdown(wait=False)
    logger.info("Shutdown complete.")


app = FastAPI(
    title       = "Political Blog AI",
    description = "Agentic AI blog — powered by News APIs + Google Gemini 1.5 Flash",
    version     = "2.0.0",
    lifespan    = lifespan,
)

# CORS — allow the React frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins     = [FRONTEND_URL] if FRONTEND_URL != "*" else ["*"],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

app.include_router(posts_router)


@app.get("/")
def root():
    return {
        "message":     "Political Blog AI API — Gemini + News edition",
        "docs":        "/docs",
        "environment": ENVIRONMENT,
        "version":     "2.0.0",
    }


@app.get("/health")
def health():
    """Azure App Service health probe — must return 200."""
    return {"status": "healthy"}


@app.post("/api/agent/run", tags=["Agent"])
def trigger_agent_manually():
    """
    Manually trigger one agent run without waiting for the scheduler.
    Useful during development — call from Swagger UI at /docs.
    """
    from agent.agent_runner import run_agent
    try:
        run_agent()
        return {"status": "success", "message": "Agent run completed"}
    except Exception as e:
        logger.error(f"Manual agent run error: {e}")
        return {"status": "error", "message": str(e)}
