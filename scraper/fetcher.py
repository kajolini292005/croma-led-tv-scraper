import logging
import random
import time
from typing import Any, Dict, Optional
import requests
from curl_cffi import requests as cffi_requests
from scraper.config import (
    BACKOFF_FACTOR,
    DEFAULT_HEADERS,
    MAX_DELAY,
    MAX_RETRIES,
    MIN_DELAY,
    REQUEST_TIMEOUT,
)

logger = logging.getLogger(__name__)


class CromaFetcher:
    """HTTP client built on Python `requests` with automatic TLS fallback on Akamai 403."""

    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        self.cffi_session = cffi_requests.Session()
        self.cffi_session.headers.update(DEFAULT_HEADERS)
        self._use_tls_fallback = False

    def _polite_sleep(self) -> None:
        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    def get_json(
        self, url: str, params: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Fetch JSON endpoint using standard `requests`, falling back on 403."""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                self._polite_sleep()
                if not self._use_tls_fallback:
                    response = self.session.get(
                        url, params=params, timeout=REQUEST_TIMEOUT
                    )
                    if response.status_code == 403:
                        logger.info(
                            "Standard `requests` received HTTP 403 (Akamai TLS check). "
                            "Switching to `curl_cffi.requests` TLS-compatible session."
                        )
                        self._use_tls_fallback = True
                        response = self.cffi_session.get(
                            url,
                            params=params,
                            impersonate="chrome",
                            timeout=REQUEST_TIMEOUT,
                        )
                else:
                    response = self.cffi_session.get(
                        url,
                        params=params,
                        impersonate="chrome",
                        timeout=REQUEST_TIMEOUT,
                    )

                if response.status_code == 200:
                    return response.json()

                if response.status_code in self.RETRYABLE_STATUS_CODES:
                    wait_time = BACKOFF_FACTOR ** attempt
                    logger.warning(
                        "Retryable HTTP %s for %s (attempt %d/%d). Waiting %.1fs...",
                        response.status_code,
                        url,
                        attempt,
                        MAX_RETRIES,
                        wait_time,
                    )
                    time.sleep(wait_time)
                    continue

                logger.error(
                    "Non-retryable HTTP %s for %s: %s",
                    response.status_code,
                    url,
                    response.text[:150],
                )
                return None

            except (requests.exceptions.Timeout, requests.exceptions.RequestException, Exception) as exc:
                wait_time = BACKOFF_FACTOR ** attempt
                logger.warning(
                    "Request exception on %s (attempt %d/%d): %s. Retrying in %.1fs...",
                    url,
                    attempt,
                    MAX_RETRIES,
                    exc,
                    wait_time,
                )
                time.sleep(wait_time)

        logger.error("Exhausted all %d retries for JSON URL: %s", MAX_RETRIES, url)
        return None

    def get_html(self, url: str) -> Optional[str]:
        """Fetch HTML page for product-level scraping using `requests` with 403 fallback."""
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "referer": "https://www.croma.com/",
        }
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                self._polite_sleep()
                if not self._use_tls_fallback:
                    response = self.session.get(
                        url, headers=headers, timeout=REQUEST_TIMEOUT
                    )
                    if response.status_code == 403:
                        self._use_tls_fallback = True
                        response = self.cffi_session.get(
                            url,
                            headers=headers,
                            impersonate="chrome",
                            timeout=REQUEST_TIMEOUT,
                        )
                else:
                    response = self.cffi_session.get(
                        url,
                        headers=headers,
                        impersonate="chrome",
                        timeout=REQUEST_TIMEOUT,
                    )

                if response.status_code == 200:
                    return response.text

                if response.status_code == 404:
                    logger.warning("Product page unavailable (404): %s", url)
                    return None

                if response.status_code in self.RETRYABLE_STATUS_CODES:
                    wait_time = BACKOFF_FACTOR ** attempt
                    logger.warning(
                        "Retryable HTTP %s for PDP %s (attempt %d/%d)",
                        response.status_code,
                        url,
                        attempt,
                        MAX_RETRIES,
                    )
                    time.sleep(wait_time)
                    continue

                logger.error("HTTP %s fetching PDP %s", response.status_code, url)
                return None

            except (requests.exceptions.Timeout, requests.exceptions.RequestException, Exception) as exc:
                logger.warning(
                    "PDP request failed for %s (attempt %d/%d): %s",
                    url,
                    attempt,
                    MAX_RETRIES,
                    exc,
                )
                time.sleep(BACKOFF_FACTOR ** attempt)

        logger.error("Exhausted all %d retries for PDP URL: %s", MAX_RETRIES, url)
        return None