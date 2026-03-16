"""
news_fetcher.py
Fetches top political news articles specifically targeting Nepal and the US.
"""

import os
import logging
import feedparser
import httpx
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

NEWSAPI_KEY   = os.getenv("NEWSAPI_KEY", "")
GUARDIAN_KEY  = os.getenv("GUARDIAN_API_KEY", "")
# Modified to focus on our specific regions
SEARCH_QUERY  = os.getenv("SEARCH_QUERY", "Nepal politics US elections")
MAX_ARTICLES  = int(os.getenv("MAX_ARTICLES", "15"))

# RSS feeds - Prioritizing Nepal and US sources
RSS_FEEDS = [
    ("The Kathmandu Post", "https://kathmandupost.com/rss/politics"),
    ("The Himalayan",      "https://thehimalayantimes.com/feed"),
    ("CNN Politics",       "http://rss.cnn.com/rss/cnn_allpolitics.rss"),
    ("Fox Politics",       "https://moxie.foxnews.com/google-publisher/politics.xml"),
    ("NPR Politics",       "https://feeds.npr.org/1014/rss.xml"),
]


# ── Shared article schema ─────────────────────────────────────────────────────
def make_article(
    url: str,
    title: str,
    content: str,
    source: str,
    image_url: str = "",
    published_at: str = "",
) -> dict:
    return {
        "url":          url.strip(),
        "title":        title.strip(),
        "content":      content.strip()[:15_000], 
        "source":       source.strip(),
        "image_url":    image_url.strip(),
        "published_at": published_at or datetime.now(timezone.utc).isoformat(),
    }


# ── Source 1: NewsAPI.org (Updated for US/Nepal) ──────────────────────────────
def fetch_from_newsapi(max_results: int = MAX_ARTICLES) -> list[dict]:
    if not NEWSAPI_KEY:
        logger.warning("NEWSAPI_KEY not set — skipping NewsAPI.")
        return []

    try:
        # We use /v2/everything instead of top-headlines to get better US/Nepal coverage
        # or we keep top-headlines but specify country='us'
        params = {
            "q":        "Nepal OR politics", # Broaden search
            "language": "en",
            "country":  "us", # Force US Top Headlines
            "pageSize": max_results,
            "apiKey":   NEWSAPI_KEY,
        }
        with httpx.Client(timeout=15) as client:
            resp = client.get("https://newsapi.org/v2/top-headlines", params=params)
            resp.raise_for_status()
            data = resp.json()

        articles = []
        for item in data.get("articles", []):
            url     = item.get("url", "")
            title   = item.get("title", "")
            content = item.get("content") or item.get("description") or ""

            if len(content) < 500 and url:
                full = fetch_full_article_text(url)
                if full: content = full

            if url and title:
                articles.append(make_article(
                    url=url, title=title, content=content,
                    source=item.get("source", {}).get("name", "NewsAPI"),
                    image_url=item.get("urlToImage", ""),
                    published_at=item.get("publishedAt", ""),
                ))
        return articles
    except Exception as e:
        logger.error(f"NewsAPI error: {e}")
        return []


# ── Source 2: The Guardian API (Filtered for Nepal/US) ────────────────────────
def fetch_from_guardian(max_results: int = MAX_ARTICLES) -> list[dict]:
    if not GUARDIAN_KEY:
        return []

    try:
        # Specifically adding "Nepal" to the query to stop getting UK news
        params = {
            "q":             "Nepal OR 'US Politics'", 
            "section":       "world", # 'politics' section is too UK-heavy
            "lang":          "en",
            "order-by":      "newest",
            "page-size":     max_results,
            "show-fields":   "bodyText,thumbnail,trailText",
            "api-key":       GUARDIAN_KEY,
        }
        with httpx.Client(timeout=15) as client:
            resp = client.get("https://content.guardianapis.com/search", params=params)
            resp.raise_for_status()
            data = resp.json()

        articles = []
        for item in data.get("response", {}).get("results", []):
            fields  = item.get("fields", {})
            content = fields.get("bodyText") or fields.get("trailText", "")
            url     = item.get("webUrl", "")
            title   = item.get("webTitle", "")
            articles.append(make_article(
                url=url, title=title, content=content, source="The Guardian",
                image_url=fields.get("thumbnail", ""),
                published_at=item.get("webPublicationDate", ""),
            ))
        return articles
    except Exception as e:
        logger.error(f"Guardian error: {e}")
        return []


# ── Source 3: RSS Feeds ───────────────────────────────────────────────────────
def fetch_from_rss(max_results: int = MAX_ARTICLES) -> list[dict]:
    articles = []
    for source_name, feed_url in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:5]: # Take top 5 from each
                url     = entry.get("link", "")
                title   = entry.get("title", "")
                content = entry.get("summary") or entry.get("description", "")
                
                if len(content) < 300 and url:
                    full = fetch_full_article_text(url)
                    if full: content = full

                if url and title:
                    articles.append(make_article(
                        url=url, title=title, content=content, source=source_name,
                        published_at=entry.get("published", ""),
                    ))
        except Exception as e:
            logger.warning(f"RSS {source_name} failed: {e}")
    return articles


def fetch_full_article_text(url: str) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; PoliticalBlogBot/1.0)"}
        with httpx.Client(timeout=10, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        body = soup.find("article") or soup.find("main")
        if body:
            return " ".join(body.get_text(" ", strip=True).split())
        paragraphs = soup.find_all("p")
        text = " ".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text()) > 60)
        return text[:15_000]
    except Exception:
        return ""


# ── Main entrypoint: UPDATED PRIORITY ─────────────────────────────────────────
def fetch_top_articles(max_results: int = MAX_ARTICLES) -> list[dict]:
    all_articles: list[dict] = []
    seen_urls: set[str]      = set()

    # REORDERED: RSS first (because it's our most targeted Nepal list), then NewsAPI (US), then Guardian
    for fetch_fn in [fetch_from_rss, fetch_from_newsapi, fetch_from_guardian]:
        if len(all_articles) >= max_results:
            break

        batch = fetch_fn(max_results)
        for article in batch:
            if article["url"] not in seen_urls and len(article["content"]) > 100:
                seen_urls.add(article["url"])
                all_articles.append(article)
                if len(all_articles) >= max_results:
                    break

    logger.info(f"Total unique articles: {len(all_articles)}")
    return all_articles

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    articles = fetch_top_articles()
    for a in articles:
        print(f"[{a['source']}] {a['title']}")