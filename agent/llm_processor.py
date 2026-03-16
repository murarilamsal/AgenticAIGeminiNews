"""
llm_processor.py
Sends a news article to Google Gemini 3.1 Flash-Lite and returns a structured 
blog post with title, summary, key points, tags, and sentiment.

Gemini 3.1 Flash-Lite (Developer Preview):
  - High-volume, low-latency performance
  - Optimized for structured JSON extraction
  - Free tier limits apply (check Google AI Studio for current RPM)
"""

import os
import json
import logging
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ── Configuration ───────────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# gemini-3.1-flash-lite-preview is the current best-in-class for JSON extraction
GEMINI_MODEL = "gemini-3.1-flash-lite-preview"

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    logger.warning("GEMINI_API_KEY not set — LLM calls will fail.")

SYSTEM_INSTRUCTION = """
You are an expert political journalist and blog editor. 
Your job is to read news article text and transform it into a well-written, 
engaging, and strictly UNBIASED blog post.
You MUST return only valid JSON — no markdown fences, no extra text.
""".strip()

PROMPT_TEMPLATE = """
Original article headline: {title}
News source: {source}

Article text:
{content}

---
Based on the article above, produce a JSON object with EXACTLY these fields:

{{
  "blog_title": "A compelling, specific blog post title (max 12 words)",
  "summary": "An engaging 3-paragraph journalistic blog summary. Paragraphs separated by \\n\\n. Write in third person, factual and balanced.",
  "key_points": [
    "Key point 1",
    "Key point 2",
    "Key point 3",
    "Key point 4",
    "Key point 5"
  ],
  "sentiment": "One of exactly: neutral | left-leaning | right-leaning",
  "tags": ["tag1", "tag2", "tag3", "tag4"]
}}
"""

def process_with_gemini(content: str, title: str, source: str) -> dict | None:
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not set in .env")

    # Safety cap context to stay efficient
    prompt = PROMPT_TEMPLATE.format(
        title=title,
        source=source,
        content=content[:15_000] 
    )

    try:
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=SYSTEM_INSTRUCTION,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                temperature=0.4,
                max_output_tokens=2000,
            ),
        )

        response = model.generate_content(prompt)
        raw = response.text.strip()
        result = json.loads(raw)

        # Validation logic
        required = ["blog_title", "summary", "key_points", "sentiment", "tags"]
        if any(f not in result for f in required):
            logger.error("Gemini response missing required fields.")
            return None

        # Post-processing cleanup
        result["sentiment"] = str(result.get("sentiment", "neutral")).lower()
        if result["sentiment"] not in ("neutral", "left-leaning", "right-leaning"):
            result["sentiment"] = "neutral"

        logger.info(f"Gemini OK: '{result['blog_title']}'")
        return result

    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        return None

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_content = "The Senate passed a $1.2T infrastructure bill with bipartisan support..."
    print(process_with_gemini(test_content, "Senate Bill Pass", "Reuters"))