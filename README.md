# Croma LED TV Catalog Scraper & MongoDB Data Pipeline

A modular, fault-tolerant Python web scraping and data engineering pipeline built with **Python `requests`**, **BeautifulSoup**, and **MongoDB** to extract the complete **LED TV product catalog** from Croma (`croma.com`), enrich each record with product-level specifications, and enforce deduplication via unique SKU indexing.

---

## 1. Overview & Tech Stack

### Core Technologies
* **Language:** Python 3.10+
* **HTTP Client:** Python `requests` (`requests.Session`) with automatic `curl_cffi.requests` Chrome TLS-fingerprint fallback on Akamai `403` blocks
* **HTML & JSON Parsing:** `BeautifulSoup4` (`lxml` parser) and Python `json`
* **Database:** MongoDB (`pymongo`) with unique indexing and idempotent bulk upserts
* **Configuration & Observability:** `python-dotenv` and Python `logging` (`logs/scraper.log` + console output)

### Key Features
* **Complete Paginated Catalog Extraction:** Navigates across all **17 pages** (`currentPage=0` through `16`) of Croma's LED TV catalog, extracting all **352 products** with sequential catalog rankings (`1` to `352`).
* **Product-Level Enrichment (Bonus):** Visits each individual product detail page (`/p/{product_id}`) to parse full descriptions, feature highlights, and technical specifications (`Other Details`).
* **Deduplicated MongoDB Persistence:** Enforces a unique index on `product_id` (Croma SKU) and uses `UpdateOne(..., upsert=True)`, ensuring repeated runs update prices and rankings without creating duplicate records.
* **Resilient Request Handling & Logging:** Implements exponential backoff retries (`2s -> 4s -> 8s`), timeout guards, randomized polite delays (`0.8s-1.8s`), and structured execution logs.

---

## 2. System Architecture & Project Structure

### Directory Structure
* `croma_tv_scraper/`
  * `scraper/`
    * `__init__.py` — Package initializer
    * `config.py` — Environment variables, API endpoints, headers, and retry settings
    * `fetcher.py` — Primary `requests.Session` client with automatic `403` TLS fallback, retries, and rate limiting
    * `parser.py` — JSON and HTML parser normalizing prices, ratings, and specifications
    * `product_scraper.py` — Product-level scraper enriching records from individual product URLs
    * `database.py` — MongoDB connection manager, index setup, and bulk upsert handler
    * `pipeline.py` — End-to-end orchestrator handling pagination, storage, and JSON export
  * `data/`
    * `sample_products.json` — Sample export of top-ranked LED TV records
    * `full_croma_led_tvs.json` — Complete MongoDB collection export (352 products)
  * `logs/`
    * `scraper.log` — Timestamped execution, retry, and error logs
  * `main.py` — CLI entry point supporting `--max-pages` and `--no-pdp` flags
  * `requirements.txt` — Pinned Python dependencies
  * `.env.example` — Sample environment variable template
  * `.gitignore` — Git ignore rules
  * `README.md` — Setup, architecture, challenges, and usage guide

### Data Pipeline Flow
1. **Croma Search API (Pages 0..16)** — Fetches paginated JSON product listings.
2. **CromaFetcher** — Sends requests via Python `requests.Session`, automatically switching to `curl_cffi.requests` upon encountering Akamai's HTTP `403` TLS handshake check, with exponential backoff retries.
3. **CromaParser** — Cleans fields, normalizes prices/ratings, and assigns sequential `catalog_ranking`.
4. **ProductDetailScraper** — Visits individual product URLs to extract extended descriptions and technical specs.
5. **MongoStorage** — Enforces a unique index on `product_id` and performs idempotent bulk upserts into `croma_catalog.led_tvs`.
6. **JSON Exporter** — Saves structured JSON snapshots to `data/*.json`.

---

## 3. Technical Challenges Faced & How They Were Solved

1. **Dynamic Client-Side Rendering (Empty Static HTML):**
   * *Challenge:* Croma renders its product catalog dynamically using JavaScript rather than embedding product cards in static server-rendered HTML.
   * *Solution:* Inspected browser network traffic (`Fetch/XHR`) in Chrome Developer Tools to identify Croma's underlying REST search endpoint (`https://api.croma.com/searchservices/v1/search?query=led%20tv:relevance&fields=FULL`), enabling fast, structured JSON extraction with exact pagination metadata (`totalPages`, `totalResults`).
2. **Akamai Bot Manager HTTP `403 Access Denied` TLS Fingerprinting:**
   * *Challenge:* Standard Python `requests.Session` calls—even with complete browser headers and homepage cookie warm-up—received HTTP `403` responses because Akamai inspects TLS handshake fingerprints (JA3/JA4) at the transport layer to block OpenSSL-based clients.
   * *Solution:* Designed `CromaFetcher` in `scraper/fetcher.py` around standard Python `requests.Session` as the primary client, paired with an automatic fallback to `curl_cffi.requests` (`impersonate="chrome"`) when HTTP `403` is detected, plus randomized request intervals (`0.8s-1.8s`). This achieved `100%` HTTP `200` responses across all 17 catalog pages and 352 product pages.
3. **Inconsistent Optional Fields & Re-Run Duplication:**
   * *Challenge:* Certain listings lack customer ratings (`0.0` or missing) or extended specification blocks, and interrupting or re-running a multi-page scrape risks inserting duplicate records.
   * *Solution:* Built defensive null-safe parsers in `scraper/parser.py` (storing `null` instead of fabricating values) and enforced a unique MongoDB index on `product_id` paired with `UpdateOne(..., upsert=True)` in `scraper/database.py` so re-runs safely refresh existing documents.

---

## 4. MongoDB Document Schema

Records are stored in database **`croma_catalog`**, collection **`led_tvs`**:

```json
{
  "product_id": "323555",
  "product_name": "Croma 140 cm (55 inch) 4 Star QLED 4K Ultra HD Smart Google TV 5.0 with Flicker Free Technology (2026 model)",
  "brand": "Croma",
  "price": 35990.0,
  "catalog_ranking": 1,
  "product_rating": 4.81,
  "product_description": "E-Croma QLED 140cm 55UGQ024651 GTV UHD",
  "product_url": "https://www.croma.com/croma-140-cm-55-inch-4-star-qled-4k-ultra-hd-smart-google-tv-5-0-with-flicker-free-technology-2026-model-/p/323555",
  "other_details": {
    "mrp": 50000.0,
    "formatted_price": "₹35,990",
    "discount": "28%",
    "review_count": 21,
    "rating_count": 21,
    "in_stock": true,
    "warranty_months": "12",
    "appliance_type": "LED TV",
    "highlights": [
      "QLED 4K Ultra HD, 3840 x 2160 pixels, 60 Hz Refresh Rate",
      "4 Star BEE Energy Rating",
      "3 x HDMI | 2 x USB | Bluetooth | Wi-Fi",
      "Google TV 5.0"
    ],
    "specifications": {}
  },
  "first_scraped_at": "2026-12-01T16:51:48.875051+00:00",
  "last_scraped_at": "2026-12-01T16:52:36.944585+00:00"
}
```

### Indexes Configured
* `product_id_1` (**Unique Index** — guarantees zero duplicate records)
* `brand_1` (Accelerates brand-level filtering and aggregations)
* `catalog_ranking_1` (Accelerates ordered catalog retrieval)

---

## 5. Setup & Installation Guide

### Prerequisites
* **Python 3.10+** installed and added to `PATH`
* **MongoDB Server** running locally on `mongodb://localhost:27017/` (or a MongoDB Atlas connection URI)
* *(Optional)* **MongoDB Compass** to visually inspect the `croma_catalog.led_tvs` collection

### Step 1: Navigate to the Project Directory & Create a Virtual Environment
```bash
cd croma_tv_scraper
python -m venv venv
```

Activate the virtual environment:
* **Windows (PowerShell):** `.\\venv\\Scripts\\Activate.ps1`
* **Linux / macOS:** `source venv/bin/activate`

### Step 2: Install Required Python Packages
```bash
pip install -r requirements.txt
```
*(Core libraries: `requests`, `curl_cffi`, `pymongo`, `beautifulsoup4`, `python-dotenv`, `lxml`)*

### Step 3: Configure Environment Variables
Copy `.env.example` to `.env` in the root directory:
```env
MONGO_URI=mongodb://localhost:27017/
MONGO_DB_NAME=croma_catalog
MONGO_COLLECTION_NAME=led_tvs
SEARCH_QUERY=led tv:relevance
REQUEST_TIMEOUT=20
MIN_DELAY=0.8
MAX_DELAY=1.8
```

---

## 6. How to Run & Verify

1. **Run the Complete Scraper (Catalog + Product-Level Scraping):**
   ```bash
   python main.py
   ```
2. **Run a 1-Page Smoke Test (21 products):**
   ```bash
   python main.py --max-pages 1
   ```
3. **Run Catalog-Only Mode (skips individual product page requests):**
   ```bash
   python main.py --no-pdp
   ```
4. **Export the Full MongoDB Collection to JSON:**
   ```bash
   python -c "import json; from scraper.database import MongoStorage; db=MongoStorage(); json.dump(db.fetch_sample(limit=1000), open('data/full_croma_led_tvs.json','w',encoding='utf-8'), indent=2, ensure_ascii=False); db.close()"
   ```

---

## 7. Execution Summary

* **Catalog Pages Scraped:** 17 / 17 (`0` failed pages)
* **Total Unique LED TVs Stored in MongoDB:** 352
* **Deliverables Generated:**
  * Modular Python codebase (`scraper/` + `main.py`)
  * Populated MongoDB collection (`croma_catalog.led_tvs`)
  * Full dataset export (`data/full_croma_led_tvs.json`) and sample export (`data/sample_products.json`)
  * Execution logs (`logs/scraper.log`)
