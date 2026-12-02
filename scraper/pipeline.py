import json
import logging
from typing import Dict
from scraper.config import DATA_DIR, DEFAULT_PARAMS, SEARCH_API_URL
from scraper.database import MongoStorage
from scraper.fetcher import CromaFetcher
from scraper.parser import CromaParser
from scraper.product_scraper import ProductDetailScraper

logger = logging.getLogger(__name__)


class CromaScrapingPipeline:
    """Coordinates paginated catalog scraping, PDP enrichment, and MongoDB storage."""

    def __init__(self, enrich_pdp: bool = True, max_pages: int = 0) -> None:
        self.fetcher = CromaFetcher()
        self.parser = CromaParser()
        self.pdp_scraper = ProductDetailScraper(self.fetcher, self.parser)
        self.storage = MongoStorage()
        self.enrich_pdp = enrich_pdp
        self.max_pages = max_pages  # 0 = scrape all available pages

    def run(self) -> Dict[str, int]:
        stats = {
            "pages_scraped": 0,
            "products_parsed": 0,
            "products_saved": 0,
            "failed_pages": 0,
        }

        current_page = 0
        total_pages = 1
        global_rank = 1

        while current_page < total_pages:
            if self.max_pages and current_page >= self.max_pages:
                logger.info("Reached configured max_pages=%d limit.", self.max_pages)
                break

            params = {**DEFAULT_PARAMS, "currentPage": current_page}
            logger.info("Fetching catalog page %d/%d...", current_page + 1, total_pages)

            payload = self.fetcher.get_json(SEARCH_API_URL, params=params)
            if not payload:
                stats["failed_pages"] += 1
                logger.error("Skipping failed page %d.", current_page)
                current_page += 1
                continue

            pagination = payload.get("pagination", {})
            total_pages = int(pagination.get("totalPages", total_pages))
            raw_products = payload.get("products", [])

            if not raw_products:
                logger.info("No products returned on page %d. Ending pagination.", current_page)
                break

            page_records = []
            for raw_item in raw_products:
                parsed = self.parser.parse_catalog_item(raw_item, catalog_ranking=global_rank)
                global_rank += 1
                if not parsed:
                    continue

                if self.enrich_pdp:
                    parsed = self.pdp_scraper.enrich_product(parsed)

                page_records.append(parsed)
                stats["products_parsed"] += 1

            saved_count = self.storage.bulk_upsert(page_records)
            stats["products_saved"] += saved_count
            stats["pages_scraped"] += 1

            logger.info(
                "Page %d/%d complete: parsed=%d, upserted=%d, total_in_db=%d",
                current_page + 1,
                total_pages,
                len(page_records),
                saved_count,
                self.storage.get_total_count(),
            )
            current_page += 1

        self._export_sample_json()
        self.storage.close()
        return stats

    def _export_sample_json(self) -> None:
        sample = self.storage.fetch_sample(limit=25)
        out_path = DATA_DIR / "sample_products.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(sample, f, indent=2, ensure_ascii=False)
        logger.info("Exported %d sample records to %s", len(sample), out_path)