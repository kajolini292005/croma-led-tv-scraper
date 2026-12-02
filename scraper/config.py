import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Croma API & Web Endpoints
BASE_WEB_URL = "https://www.croma.com"
SEARCH_API_URL = "https://api.croma.com/searchservices/v1/search"
SEARCH_QUERY = os.getenv("SEARCH_QUERY", "led tv:relevance")

DEFAULT_PARAMS = {
    "query": SEARCH_QUERY,
    "fields": "FULL",
    "channel": "WEB",
    "channelCode": "400049",
    "spellOpt": "DEFAULT",
}

DEFAULT_HEADERS = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-GB,en-US;q=0.9,en;q=0.8",
    "origin": "https://www.croma.com",
    "referer": "https://www.croma.com/",
}

# Scraper & Retry Configuration
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", 20))
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0
MIN_DELAY = float(os.getenv("MIN_DELAY", 0.8))
MAX_DELAY = float(os.getenv("MAX_DELAY", 1.8))

# MongoDB Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "croma_catalog")
MONGO_COLLECTION_NAME = os.getenv("MONGO_COLLECTION_NAME", "led_tvs")

# Output & Log Paths
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)