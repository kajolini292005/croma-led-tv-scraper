import logging
from typing import Any, Dict
from scraper.fetcher import CromaFetcher
from scraper.parser import CromaParser

logger = logging.getLogger(__name__)


class ProductDetailScraper:
    """Enriches catalog records with product-page specifications and descriptions."""

    def __init__(self, fetcher: CromaFetcher, parser: CromaParser) -> None:
        self.fetcher = fetcher
        self.parser = parser

    def enrich_product(self, product: Dict[str, Any]) -> Dict[str, Any]:
        url = product.get("product_url")
        if not url:
            return product

        html = self.fetcher.get_html(url)
        if not html:
            logger.warning(
                "Could not fetch PDP for product_id=%s; keeping catalog-level details.",
                product.get("product_id"),
            )
            return product

        pdp_details = self.parser.parse_product_page(html)

        if pdp_details.get("full_description"):
            product["product_description"] = pdp_details["full_description"]

        if pdp_details.get("specifications"):
            product["other_details"]["specifications"] = pdp_details["specifications"]

        return product