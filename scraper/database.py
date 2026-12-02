import logging
from datetime import datetime, timezone
from typing import Any, Dict, List
from pymongo import MongoClient, UpdateOne
from pymongo.errors import PyMongoError
from scraper.config import MONGO_COLLECTION_NAME, MONGO_DB_NAME, MONGO_URI

logger = logging.getLogger(__name__)


class MongoStorage:
    """Handles MongoDB connection, unique indexing, upserts, and JSON exports."""

    def __init__(self) -> None:
        self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        self.db = self.client[MONGO_DB_NAME]
        self.collection = self.db[MONGO_COLLECTION_NAME]
        self._ensure_indexes()

    def _ensure_indexes(self) -> None:
        """Create a unique index on product_id to prevent duplicate records."""
        try:
            self.collection.create_index("product_id", unique=True)
            self.collection.create_index("brand")
            self.collection.create_index("catalog_ranking")
            logger.info(
                "MongoDB connected (%s.%s) with unique index on product_id.",
                MONGO_DB_NAME,
                MONGO_COLLECTION_NAME,
            )
        except PyMongoError as exc:
            logger.error("Failed to initialize MongoDB indexes: %s", exc)
            raise

    def upsert_product(self, product: Dict[str, Any]) -> bool:
        """Insert or update a single product document idempotently."""
        now_iso = datetime.now(timezone.utc).isoformat()
        product["last_scraped_at"] = now_iso

        try:
            self.collection.update_one(
                {"product_id": product["product_id"]},
                {
                    "$set": product,
                    "$setOnInsert": {"first_scraped_at": now_iso},
                },
                upsert=True,
            )
            return True
        except PyMongoError as exc:
            logger.error(
                "MongoDB upsert failed for product_id=%s: %s",
                product.get("product_id"),
                exc,
            )
            return False

    def bulk_upsert(self, products: List[Dict[str, Any]]) -> int:
        """Batch upsert a list of products for high throughput."""
        if not products:
            return 0

        now_iso = datetime.now(timezone.utc).isoformat()
        operations = []
        for item in products:
            item["last_scraped_at"] = now_iso
            operations.append(
                UpdateOne(
                    {"product_id": item["product_id"]},
                    {
                        "$set": item,
                        "$setOnInsert": {"first_scraped_at": now_iso},
                    },
                    upsert=True,
                )
            )

        try:
            result = self.collection.bulk_write(operations, ordered=False)
            return result.upserted_count + result.modified_count
        except PyMongoError as exc:
            logger.error("MongoDB bulk_write error: %s", exc)
            return 0

    def get_total_count(self) -> int:
        return self.collection.count_documents({})

    def fetch_sample(self, limit: int = 10) -> List[Dict[str, Any]]:
        cursor = self.collection.find({}, {"_id": 0}).sort("catalog_ranking", 1).limit(limit)
        return list(cursor)

    def close(self) -> None:
        self.client.close()