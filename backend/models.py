"""
models.py
SQLAlchemy ORM model for a blog post generated from a news article.
Key fields vs the old YouTube version:
  - article_url replaces video_id as the unique identifier
  - source_name replaces channel
  - blog_summary replaces summary (clearer naming)
  - content_snippet replaces transcript_snippet
"""

import json
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime
from backend.database import Base


class BlogPost(Base):
    __tablename__ = "blog_posts"

    id               = Column(Integer, primary_key=True, index=True)
    article_url      = Column(String(1000), unique=True, index=True, nullable=False)
    original_title   = Column(String(500), nullable=False)
    blog_title       = Column(String(300), nullable=False)
    source_name      = Column(String(200))
    image_url        = Column(String(1000))
    published_at     = Column(String(50))
    blog_summary     = Column(Text, nullable=False)
    _key_points      = Column("key_points", Text)    # stored as JSON array string
    sentiment        = Column(String(30), default="neutral")
    _tags            = Column("tags", Text)           # stored as JSON array string
    content_snippet  = Column(Text)                   # first 500 chars of article
    created_at       = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # ── key_points property: transparently serialise/deserialise JSON ─────────
    @property
    def key_points(self) -> list[str]:
        return json.loads(self._key_points) if self._key_points else []

    @key_points.setter
    def key_points(self, value: list[str]):
        self._key_points = json.dumps(value)

    # ── tags property ─────────────────────────────────────────────────────────
    @property
    def tags(self) -> list[str]:
        return json.loads(self._tags) if self._tags else []

    @tags.setter
    def tags(self, value: list[str]):
        self._tags = json.dumps(value)

    def to_dict(self) -> dict:
        return {
            "id":             self.id,
            "article_url":    self.article_url,
            "original_title": self.original_title,
            "blog_title":     self.blog_title,
            "source_name":    self.source_name,
            "image_url":      self.image_url,
            "published_at":   self.published_at,
            "blog_summary":   self.blog_summary,
            "key_points":     self.key_points,
            "sentiment":      self.sentiment,
            "tags":           self.tags,
            "content_snippet":self.content_snippet,
            "created_at":     self.created_at.isoformat() if self.created_at else None,
        }
