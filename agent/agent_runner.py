"""
agent_runner.py
The core agent loop. Called every 30 minutes by APScheduler.

Orchestrates:
  1. Fetch top political news articles (Guardian → NewsAPI → RSS)
  2. Deduplicate — skip articles already in the database
  3. Send article text to Gemini → get blog title, summary, key points
  4. Save the blog post to SQLite
"""

import sys
import os
import logging
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.news_fetcher import fetch_top_articles
from agent.llm_processor import process_with_gemini
from backend.database import SessionLocal
from backend.models import BlogPost

logger = logging.getLogger(__name__)


def article_already_saved(db, url: str) -> bool:
    """Return True if this article URL is already in the database."""
    return db.query(BlogPost).filter(BlogPost.article_url == url).first() is not None


def run_agent():
    """
    Main agent function — runs on schedule or can be triggered manually.
    Fetch → Deduplicate → LLM → Save.
    """
    logger.info("=" * 60)
    logger.info(f"Agent run started: {datetime.now(timezone.utc).isoformat()}")
    logger.info("=" * 60)

    # Step 1: Fetch articles from all sources
    articles = fetch_top_articles()
    if not articles:
        logger.warning("No articles fetched. Ending agent run.")
        return

    logger.info(f"Fetched {len(articles)} articles total")

    db = SessionLocal()
    processed = 0
    skipped   = 0

    try:
        for idx, article in enumerate(articles, start=1):
            url   = article["url"]
            title = article["title"]

            logger.info(f"[{idx}/{len(articles)}] '{title[:70]}'")

            # Step 2: Deduplicate by URL
            if article_already_saved(db, url):
                logger.info("  → Already in DB. Skipping.")
                skipped += 1
                continue

            # Skip articles with too little content to summarise well
            if len(article["content"]) < 100:
                logger.warning("  → Content too short. Skipping.")
                skipped += 1
                continue

            # Step 3: Gemini LLM processing
            result = process_with_gemini(
                content = article["content"],
                title   = title,
                source  = article["source"],
            )
            if not result:
                logger.error("  → LLM failed. Skipping.")
                skipped += 1
                continue

            # Step 4: Save to database
            post = BlogPost(
                article_url      = url,
                original_title   = title,
                blog_title       = result["blog_title"],
                source_name      = article["source"],
                image_url        = article.get("image_url", ""),
                published_at     = article.get("published_at", ""),
                blog_summary     = result["summary"],
                key_points       = result["key_points"],   # property setter → JSON
                sentiment        = result["sentiment"],
                tags             = result["tags"],           # property setter → JSON
                content_snippet  = article["content"][:500],
            )
            db.add(post)
            db.commit()
            db.refresh(post)

            logger.info(f"  → Saved post ID {post.id}: '{result['blog_title']}'")
            processed += 1

    except Exception as e:
        logger.error(f"Unhandled agent error: {e}", exc_info=True)
        db.rollback()
    finally:
        db.close()

    logger.info(f"Agent run complete — Processed: {processed}, Skipped: {skipped}")


if __name__ == "__main__":
    logging.basicConfig(
        level  = logging.INFO,
        format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_agent()
