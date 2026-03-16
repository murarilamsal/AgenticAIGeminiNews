# Political Blog AI — Gemini + News APIs

Agentic AI that automatically fetches political news, summarises it with Google Gemini 1.5 Flash, and exposes the generated blog posts via a FastAPI REST API.

---

## System Flow Diagram

```mermaid
flowchart TD
    A([python run.py]) --> B[FastAPI App\nbackend/main.py]

    B --> C[Init SQLite DB\ndatabase.py]
    B --> D[APScheduler\nevery 30 min]
    B --> E[REST API\nbackend/routes/posts.py]

    D -->|triggers| F[Agent Runner\nagent/agent_runner.py]
    B -->|startup + POST /api/agent/run| F

    F --> G[News Fetcher\nagent/news_fetcher.py]

    G --> G1[NewsAPI.org\ntop headlines]
    G --> G2[The Guardian API\nfull article text]
    G --> G3[RSS Feeds\nBBC · Reuters · AP · NPR]

    G1 & G2 & G3 -->|unified article dicts| H{Deduplicate\nby article_url}

    H -->|already in DB| I[Skip]
    H -->|content too short| I
    H -->|new article| J[LLM Processor\nagent/llm_processor.py]

    J --> K[Gemini 1.5 Flash\ngoogle-generativeai]
    K -->|structured JSON| L[blog_title\nsummary\nkey_points\nsentiment\ntags]

    L --> M[(SQLite\nblog.db\nBlogPost table)]

    E --> N[GET /api/posts/]
    E --> O[GET /api/posts/latest]
    E --> P[GET /api/posts/stats]
    E --> Q[GET /api/posts/{id}]

    M -->|query| N & O & P & Q

    style A fill:#4CAF50,color:#fff
    style K fill:#4285F4,color:#fff
    style M fill:#FF9800,color:#fff
    style B fill:#9C27B0,color:#fff
```

---

## Installation Steps

### 1. Prerequisites

- Python **3.11+** installed
- Git (optional)
- API keys — see below for how to get each one free:

#### 🔑 Google Gemini API Key *(Required)*
1. Go to **[https://aistudio.google.com](https://aistudio.google.com)**
2. Sign in with your Google account
3. Click **"Get API Key"** → **"Create API key"**
4. Copy the key — paste it as `GEMINI_API_KEY` in your `.env` file
> Free tier: 15 requests/min · 1,000,000 tokens/day · No credit card needed

#### 🔑 NewsAPI Key *(Optional)*
1. Go to **[https://newsapi.org/register](https://newsapi.org/register)**
2. Fill in your name, email, and password → click **"Submit"**
3. Your API key is shown immediately on the next page and emailed to you
4. Paste it as `NEWSAPI_KEY` in your `.env` file
> Free tier: 100 requests/day · Developer plan is completely free

#### 🔑 The Guardian API Key *(Optional)*
1. Go to **[https://open-platform.theguardian.com/access/](https://open-platform.theguardian.com/access/)**
2. Click **"Register for a developer key"**
3. Fill in your name, email, and intended use → click **"Register"**
4. The key is emailed to you within a few minutes
5. Paste it as `GUARDIAN_API_KEY` in your `.env` file
> Free tier: Unlimited requests · Full article body text included

> **Note:** If you only have the Gemini key, the agent will still work using the free RSS feeds from BBC, Reuters, AP, and NPR — no news API keys required.

---

### 2. Clone / Set Up Project

```powershell
cd C:\ENMAnalytics\AgenticAI\AgenticAIGeminiNews
```

---

### 3. Create & Activate Virtual Environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
### 4. Install Dependencies
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
---

### 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 5. verify requirements.txt installation 
./.venv/bin/python -c "import fastapi, google.generativeai, sqlalchemy; print('🚀 System Check Passed: Backend, AI, and Database modules are ready!')"

### 5. Create `.env` File

Create a `.env` file in the project root with:

```env
# Required — get free key at https://aistudio.google.com
GEMINI_API_KEY=your_gemini_key_here

# Optional — 100 req/day free at https://newsapi.org/register
NEWSAPI_KEY=your_newsapi_key_here

# Optional — unlimited free at https://open-platform.theguardian.com/access/
GUARDIAN_API_KEY=your_guardian_key_here

# Tuning (optional — these are the defaults)
SEARCH_QUERY=politics
MAX_ARTICLES=10
SCHEDULE_INTERVAL_MINUTES=30

# DB (optional — defaults to local SQLite)
DATABASE_URL=sqlite:///./blog.db
ENVIRONMENT=development
FRONTEND_URL=*
```

> **Only `GEMINI_API_KEY` is required.** The agent falls back to free RSS feeds (BBC, Reuters, AP, NPR) if no news API keys are provided.

---

### 6. Run the Application

```powershell
python run.py
```

On startup it will:
1. Create `blog.db` (SQLite) automatically
2. Run the agent **immediately** to populate initial posts
3. Schedule the agent to run **every 30 minutes**
4. Serve the API at `http://localhost:8000`

---

### 7. Test the API

| URL | Description |
|-----|-------------|
| `http://localhost:8000/docs` | Swagger UI — interactive API explorer |
| `http://localhost:8000/api/posts/latest` | 10 newest blog posts |
| `http://localhost:8000/api/posts/` | All posts (paginated, filterable) |
| `http://localhost:8000/api/posts/stats` | Totals by sentiment & source |
| `http://localhost:8000/api/agent/run` | Manually trigger agent (POST) |
| `http://localhost:8000/health` | Health check |

---

## Architecture Summary

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Entry point | `run.py` + Uvicorn | Dev server with hot-reload |
| Web framework | FastAPI | REST API + Swagger docs |
| Scheduler | APScheduler | Runs agent every 30 min |
| News sources | NewsAPI · Guardian · RSS | Raw article fetching |
| AI processing | Gemini 1.5 Flash | Title · summary · tags · sentiment |
| Database | SQLite (SQLAlchemy ORM) | Stores generated blog posts |

---

## Project Structure

```
AgenticAIGeminiNews/
├── run.py                        # Local dev entry point — starts uvicorn
├── requirements.txt              # All Python dependencies
├── .env                          # API keys & config (create this yourself)
├── blog.db                       # SQLite database (auto-created on first run)
├── agent/
│   ├── agent_runner.py           # Core agent loop: fetch → deduplicate → LLM → save
│   ├── news_fetcher.py           # Fetches articles from NewsAPI, Guardian, RSS
│   └── llm_processor.py          # Sends article to Gemini, returns structured blog JSON
└── backend/
    ├── main.py                   # FastAPI app, APScheduler setup, lifespan events
    ├── database.py               # SQLAlchemy engine, session, Base, init_db()
    ├── models.py                 # BlogPost ORM model with key_points/tags as JSON
    └── routes/
        └── posts.py              # REST endpoints: list, latest, stats, get by ID
```


# Frontend  part:

# Create the React app
npx create-react-app frontend

# Move into the folder and install icons for a better look
cd frontend
npm install lucide-react