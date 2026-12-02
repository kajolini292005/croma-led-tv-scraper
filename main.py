import argparse
import logging
import sys
from scraper.config import LOGS_DIR
from scraper.pipeline import CromaScrapingPipeline


def configure_logging() -> None:
    log_file = LOGS_DIR / "scraper.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Croma LED TV Catalog Scraper")
    parser.add_argument(
        "--no-pdp",
        action="store_true",
        help="Skip individual product page requests for fast catalog-only testing",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="Limit number of catalog pages to scrape (0 = all pages)",
    )
    args = parser.parse_args()

    configure_logging()
    logger = logging.getLogger("main")
    logger.info("Starting Croma LED TV Scraper (enrich_pdp=%s, max_pages=%s)", not args.no_pdp, args.max_pages)

    pipeline = CromaScrapingPipeline(
        enrich_pdp=not args.no_pdp,
        max_pages=args.max_pages,
    )
    summary = pipeline.run()
    logger.info("Scraping finished. Summary: %s", summary)


if __name__ == "__main__":
    main()