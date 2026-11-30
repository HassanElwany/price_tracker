#!/usr/bin/env python3
"""Scrape Noon for one product and save the rows to CSV.

The market defaults to Saudi Arabia and the query defaults to ``laptop``.
Override them with ``PRICE_TRACKER_MARKET`` and ``PRICE_TRACKER_PRODUCT``.
This script scrapes Noon only. Use ``main.py`` to scrape Amazon and Noon.
"""

from __future__ import annotations

import logging

from browser import PriceScraper
from config import get_default_market, get_default_product
from main import save_results

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Run the Noon scraper with environment-variable parameters."""
    logger.info("=" * 60)
    logger.info("Starting Price Tracker (Noon extraction)")
    logger.info("=" * 60)

    market = get_default_market()
    product = get_default_product()

    logger.info(f"Market: {market}")
    logger.info(f"Product: {product}")

    scraper = PriceScraper(market)
    all_results = []

    try:
        logger.info("\n🔍 Scraping Noon...")
        noon_results = scraper.scrape_noon(product, debug=False)
        all_results.extend(noon_results)
        logger.info(f"✓ Scraped {len(noon_results)} products from Noon")

    except Exception as exc:
        logger.error(f"✗ Error during scraping: {exc}")
    finally:
        scraper.close()

    logger.info(f"\n{'=' * 60}")
    logger.info(f"Total Results: {len(all_results)} products")
    logger.info(f"{'=' * 60}")

    if all_results:
        for i, result in enumerate(all_results[:3], 1):
            logger.info(f"\n[{i}] {result['product'][:60]}")
            logger.info(f"    Current: {result.get('price_current', 'N/A')} SAR")
            logger.info(f"    Original: {result.get('price_original', 'N/A')} SAR")
            logger.info(f"    Discount: {result.get('discount_percent', 'N/A')}%")

        csv_file = save_results(all_results)

        if csv_file:
            logger.info(f"\n✓ SUCCESS: {len(all_results)} products extracted and saved!")
    else:
        logger.warning("⚠ No results to save")


if __name__ == "__main__":
    main()
