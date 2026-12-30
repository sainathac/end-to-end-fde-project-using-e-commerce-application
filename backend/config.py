import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
JUICE_SHOP_URL = os.getenv("JUICE_SHOP_URL", "http://localhost:3000")
CHROMA_URL = os.getenv("CHROMA_URL", "http://localhost:8001")
