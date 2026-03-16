"""
posts.py — FastAPI routes for blog posts.
All endpoints return JSON consumed by the React frontend.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import BlogPost

router = APIRouter(prefix="/api/posts", tags=["Blog Posts"])


@router.get("/")
def list_posts(
    skip:      int = Query(0,    ge=0,                description="Offset for pagination"),
    limit:     int = Query(20,   ge=1, le=100,        description="Page size (max 100)"),
    sentiment: str = Query(None,                      description="Filter: neutral | left-leaning | right-leaning"),
    source:    str = Query(None,                      description="Filter by source name"),
    tag:       str = Query(None,                      description="Filter by tag"),
    db: Session = Depends(get_db),
):
    """List posts newest-first with optional filters and pagination."""
    query = db.query(BlogPost).order_by(desc(BlogPost.created_at))

    if sentiment:
        query = query.filter(BlogPost.sentiment == sentiment)
    if source:
        query = query.filter(BlogPost.source_name == source)
    if tag:
        # JSON array stored as string — LIKE is fine for SQLite
        query = query.filter(BlogPost._tags.contains(tag))

    total = query.count()
    posts = query.offset(skip).limit(limit).all()

    return {
        "total": total,
        "skip":  skip,
        "limit": limit,
        "posts": [p.to_dict() for p in posts],
    }


@router.get("/latest")
def latest_posts(db: Session = Depends(get_db)):
    """Return the 10 most recently created posts — used by the React homepage."""
    posts = (
        db.query(BlogPost)
        .order_by(desc(BlogPost.created_at))
        .limit(10)
        .all()
    )
    return [p.to_dict() for p in posts]


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """High-level counts for the blog stats banner."""
    total = db.query(BlogPost).count()
    by_sentiment = {
        label: db.query(BlogPost).filter(BlogPost.sentiment == label).count()
        for label in ["neutral", "left-leaning", "right-leaning"]
    }
    # All unique source names
    sources = [
        row[0] for row in db.query(BlogPost.source_name).distinct().all() if row[0]
    ]
    latest = db.query(BlogPost).order_by(desc(BlogPost.created_at)).first()
    return {
        "total_posts":  total,
        "by_sentiment": by_sentiment,
        "sources":      sources,
        "last_updated": latest.created_at.isoformat() if latest else None,
    }


@router.get("/{post_id}")
def get_post(post_id: int, db: Session = Depends(get_db)):
    """Fetch a single blog post by its database ID."""
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail=f"Post {post_id} not found")
    return post.to_dict()
