import json
import logging
import re
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
from scraper.config import BASE_WEB_URL

logger = logging.getLogger(__name__)


class CromaParser:
    """Extracts and normalizes product fields from Croma API JSON and PDP HTML."""

    @staticmethod
    def _clean_text(value: Any) -> Optional[str]:
        if value is None:
            return None
        text = re.sub(r"\s+", " ", str(value)).strip()
        return text if text else None

    @staticmethod
    def _parse_html_bullets(html_snippet: Optional[str]) -> List[str]:
        if not html_snippet:
            return []
        soup = BeautifulSoup(html_snippet, "lxml")
        items = [
            re.sub(r"\s+", " ", li.get_text(" ", strip=True)).strip()
            for li in soup.find_all("li")
        ]
        if items:
            return [i for i in items if i]
        plain = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
        return [plain] if plain else []

    def parse_catalog_item(
        self, raw: Dict[str, Any], catalog_ranking: int
    ) -> Optional[Dict[str, Any]]:
        """Parse a single product dict from the Croma search API response."""
        product_id = self._clean_text(raw.get("code"))
        name = self._clean_text(raw.get("name"))
        if not product_id or not name:
            logger.warning("Skipping malformed product without code/name at rank %d", catalog_ranking)
            return None

        price_obj = raw.get("price") or {}
        mrp_obj = raw.get("mrp") or {}

        selling_price = price_obj.get("value") if isinstance(price_obj, dict) else None
        mrp_price = mrp_obj.get("value") if isinstance(mrp_obj, dict) else None

        raw_rating = raw.get("averageRating") or raw.get("finalReviewRating")
        rating = round(float(raw_rating), 2) if raw_rating and float(raw_rating) > 0 else None

        rel_url = self._clean_text(raw.get("url")) or ""
        product_url = (
            rel_url
            if rel_url.startswith("http")
            else f"{BASE_WEB_URL}{rel_url if rel_url.startswith('/') else '/' + rel_url}"
        )

        highlights = self._parse_html_bullets(raw.get("quickViewDesc"))
        summary = self._clean_text(raw.get("summary"))
        description = summary or (" | ".join(highlights) if highlights else None)

        warranty_raw = raw.get("standardWarranty")
        warranty_months = (
            warranty_raw[0]
            if isinstance(warranty_raw, list) and warranty_raw
            else self._clean_text(warranty_raw)
        )

        other_details: Dict[str, Any] = {
            "mrp": mrp_price,
            "formatted_price": price_obj.get("formattedValue") if isinstance(price_obj, dict) else None,
            "discount": self._clean_text(raw.get("discountValue") or raw.get("discount")),
            "review_count": raw.get("numberOfReviews") or raw.get("finalReviewRatingCount") or 0,
            "rating_count": raw.get("numberOfRatings") or 0,
            "in_stock": bool(raw.get("stockFlag", True)),
            "warranty_months": warranty_months,
            "appliance_type": self._clean_text(raw.get("applianceType")),
            "highlights": highlights,
            "specifications": {},
        }

        return {
            "product_id": product_id,
            "product_name": name,
            "brand": self._clean_text(raw.get("manufacturer")) or name.split()[0],
            "price": float(selling_price) if selling_price is not None else None,
            "catalog_ranking": catalog_ranking,
            "product_rating": rating,
            "product_description": description,
            "product_url": product_url,
            "other_details": other_details,
        }

    def parse_product_page(self, html: str) -> Dict[str, Any]:
        """Extract detailed specifications and full description from a product HTML page."""
        soup = BeautifulSoup(html, "lxml")
        specs: Dict[str, str] = {}
        full_description: Optional[str] = None

        # Strategy 1: Parse embedded __INITIAL_DATA__ JSON script if present
        for script in soup.find_all("script"):
            script_text = script.string or ""
            if "window.__INITIAL_DATA__" in script_text:
                match = re.search(r"window\.__INITIAL_DATA__\s*=\s*(\{.*?\});?\s*$", script_text, re.DOTALL)
                if match:
                    try:
                        init_data = json.loads(match.group(1))
                        pdp = (
                            init_data.get("pdpReducer", {}).get("pdpData", {})
                            or init_data.get("productDetails", {})
                        )
                        if isinstance(pdp, dict):
                            desc_html = pdp.get("description") or pdp.get("summary")
                            if desc_html:
                                full_description = self._clean_text(
                                    BeautifulSoup(desc_html, "lxml").get_text(" ", strip=True)
                                )
                            for group in pdp.get("classifications", []):
                                for feat in group.get("features", []):
                                    fname = self._clean_text(feat.get("name"))
                                    fvals = [
                                        self._clean_text(v.get("value"))
                                        for v in feat.get("featureValues", [])
                                        if v.get("value")
                                    ]
                                    if fname and fvals:
                                        specs[fname] = ", ".join(fvals)
                    except (json.JSONDecodeError, AttributeError):
                        pass

        # Strategy 2: Fallback DOM specification lists/tables
        if not specs:
            for li in soup.select("ul.cp-specification-info li, div.cp-specification li"):
                parts = [self._clean_text(el.get_text(" ", strip=True)) for el in li.find_all(["h4", "p", "span", "div"], recursive=False)]
                parts = [p for p in parts if p]
                if len(parts) >= 2:
                    specs[parts[0]] = parts[1]

        return {
            "full_description": full_description,
            "specifications": specs,
        }