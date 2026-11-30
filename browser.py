"""
Web scraping module using Selenium for e-commerce price tracking.

This module contains the PriceScraper class which handles automated
browser-based scraping of Amazon and Noon platforms using Selenium WebDriver.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

from config import (
    AMAZON_MARKETS,
    NOON_MARKETS,
    build_amazon_search_url,
    build_noon_search_url,
    get_amazon_wait_seconds,
    get_headless,
    get_noon_wait_seconds,
    get_page_load_timeout,
    get_user_agent,
)
from pricing import parse_noon_price

# Configure logging for debugging scraping operations
logger = logging.getLogger(__name__)

# ============================================================================
# CONSTANTS: CSS selectors and XPaths for web scraping
# ============================================================================

# Product XPath selectors for Amazon
# WHY: Using data-component-type attribute is more reliable than CSS classes
# which Amazon frequently changes. XPath allows us to target structural elements.
AMAZON_PRODUCT_XPATH = '//div[@data-component-type="s-search-result"]'

# Product XPath selector for Noon
# WHY: data-qa attributes are typically stable identifiers used by Noon for testing
NOON_PRODUCT_XPATH = '//div[@data-qa="plp-product-box"]'

# Re-exported so existing imports from this module keep working.
__all__ = [
    "AMAZON_MARKETS",
    "AMAZON_PRODUCT_XPATH",
    "NOON_MARKETS",
    "NOON_PRODUCT_XPATH",
    "PriceScraper",
    "parse_noon_price",
]


class PriceScraper:
    """
    Automated web scraper for price tracking across e-commerce platforms.

    Uses Selenium WebDriver with Chrome. Headless mode is the default;
    set ``PRICE_TRACKER_HEADLESS=0`` to show the window.

    Attributes:
        market: The market/region to scrape (for example ``"Saudi Arabia"``).
        driver: Selenium Chrome WebDriver instance.
    """

    def __init__(self, market: str) -> None:
        """
        Initialize the price scraper with a specific market.

        WHY: Initializing the browser once and reusing it is more efficient than
        creating new browser instances for each scraping operation.

        Args:
            market: The market to scrape (for example ``"Saudi Arabia"`` or ``"UAE"``).
                Unknown names fall back to Saudi Arabia when a search URL is built.
        """
        self.market = market
        self.driver = self._setup_driver()

    def _setup_driver(self) -> webdriver.Chrome:
        """
        Configure and initialize Chrome WebDriver with optimization options.

        Headless mode, the page-load timeout, and the user-agent come from
        ``get_headless``, ``get_page_load_timeout``, and ``get_user_agent``.

        Returns:
            Configured Chrome WebDriver instance.
        """
        chrome_options = Options()

        # Run browser in background without opening a window unless disabled.
        if get_headless():
            chrome_options.add_argument("--headless")

        # Disable shared memory usage to avoid crashes on systems with limited resources
        chrome_options.add_argument("--disable-dev-shm-usage")

        # Disable sandboxing - may be required on some systems
        chrome_options.add_argument("--no-sandbox")

        # Add user-agent to avoid bot detection
        # WHY: Many sites block requests from headless browsers. Adding a real user-agent
        # makes the request look like it's coming from a regular browser
        chrome_options.add_argument(f"user-agent={get_user_agent()}")
        
        # Additional performance optimizations
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-extensions")
        
        driver = webdriver.Chrome(options=chrome_options)

        # Set page load timeout - if page takes longer than this, raise exception
        driver.set_page_load_timeout(get_page_load_timeout())
        
        logger.info(f"✓ Chrome WebDriver initialized for {self.market}")
        return driver
    
    def _extract_title(self, element):
        """
        Extract title from a product element using multiple fallback selectors.
        
        WHY: Amazon and Noon frequently change their HTML structure.
        Using multiple selectors makes the scraper robust to these changes.
        
        Args:
            element: WebElement to extract title from
            
        Returns:
            str: Title string or "N/A" if not found
        """
        try:
            # Strategy 1: Try h2 heading (most common)
            try:
                title_elem = element.find_element(By.XPATH, ".//h2")
                title_text = title_elem.text.strip()
                if title_text:
                    return title_text
            except Exception:
                pass
            
            # Strategy 2: Try h3 heading
            try:
                title_elem = element.find_element(By.XPATH, ".//h3")
                title_text = title_elem.text.strip()
                if title_text:
                    return title_text
            except Exception:
                pass
            
            # Strategy 3: Try span with specific data attribute (Amazon format)
            try:
                title_elem = element.find_element(By.XPATH, ".//span[@data-component-type='s-title']")
                title_text = title_elem.text.strip()
                if title_text:
                    return title_text
            except Exception:
                pass
            
            # Strategy 4: Try any element with large text (likely title)
            try:
                # Look for elements with substantial text content
                spans = element.find_elements(By.XPATH, ".//*[string-length(normalize-space(text())) > 10]")
                for span in spans:
                    text = span.text.strip()
                    if text and len(text) > 10:
                        return text
            except Exception:
                pass
            
            return "N/A"
        
        except Exception as e:
            logger.debug(f"Error extracting title: {e}")
            return "N/A"
    
    def _parse_noon_price(self, price_string: str | None) -> dict[str, int | str]:
        """Parse Noon card text. See :func:`pricing.parse_noon_price`."""
        return parse_noon_price(price_string)

    def _extract_price(self, element, debug=False):
        """
        Extract price from a product element using multiple selector strategies.
        
        WHY: E-commerce sites frequently change their HTML structure. Using multiple
        selectors in order of preference ensures we can find prices even after updates.
        This "fallback" pattern is more robust than relying on a single selector.
        
        Args:
            element: Selenium WebElement representing a product
            debug (bool): If True, logs all attempted selectors
            
        Returns:
            str: Extracted price or "N/A" if not found
        """
        try:
            strategies_tried = []
            
            # Strategy 1: Try the newer Noon/Amazon price CSS class (common format)
            # WHY: a-price-whole is more specific and typically used for whole prices
            try:
                price_elem = element.find_element(By.CLASS_NAME, "a-price-whole")
                price_text = price_elem.get_attribute("innerText")
                if price_text:
                    if debug:
                        logger.debug(f"  ✓ Found price via a-price-whole: {price_text.strip()}")
                    return price_text.strip()
                strategies_tried.append("a-price-whole (found but empty)")
            except Exception:
                strategies_tried.append("a-price-whole")
            
            # Strategy 2: Try generic price-related class
            # WHY: Using contains() makes this selector more flexible and
            # tolerant of small changes in class names
            try:
                price_elem = element.find_element(By.XPATH, ".//*[contains(@class, 'price')]")
                price_text = price_elem.text
                if price_text:
                    if debug:
                        logger.debug(f"  ✓ Found price via price class: {price_text.strip()}")
                    return price_text.strip()
                strategies_tried.append("price class (found but empty)")
            except Exception:
                strategies_tried.append("price class")
            
            # Strategy 3: Try data-price attribute (some platforms use this)
            # WHY: Data attributes are often more stable than CSS classes
            try:
                price_text = element.get_attribute("data-price")
                if price_text:
                    if debug:
                        logger.debug(f"  ✓ Found price via data-price: {price_text.strip()}")
                    return price_text.strip()
                strategies_tried.append("data-price")
            except Exception:
                strategies_tried.append("data-price")
            
            # Strategy 4: Look for SAR/AED currency indicators (Noon/Saudi specific)
            try:
                currency_elem = element.find_element(By.XPATH, ".//*[contains(text(), 'SAR') or contains(text(), 'AED')]")
                price_text = currency_elem.text
                if price_text:
                    if debug:
                        logger.debug(f"  ✓ Found price via currency indicator: {price_text.strip()}")
                    return price_text.strip()
                strategies_tried.append("Currency indicator")
            except Exception:
                strategies_tried.append("Currency indicator")
            
            if debug:
                logger.debug(f"  ✗ No price found. Tried: {', '.join(strategies_tried)}")
            
            return "N/A"
        
        except Exception as e:
            logger.debug(f"Error extracting price: {e}")
            return "N/A"
    
    def scrape_amazon(self, search_query: str) -> list[dict[str, Any]]:
        """
        Scrape product prices from Amazon for a given search query.

        WHY: Separating scraping logic by platform makes the code modular and
        allows us to handle platform-specific quirks (different selectors, timing, etc.)

        Args:
            search_query: Product to search for (for example ``"laptop"``).

        Returns:
            Dicts with keys ``platform``, ``product``, ``price``, and ``link``.
        """
        results = []
        
        try:
            # Construct Amazon search URL. The query is percent-encoded.
            search_url = build_amazon_search_url(self.market, search_query)
            
            logger.debug(f"Loading Amazon URL: {search_url}")
            self.driver.get(search_url)
            
            # Wait for products to load - using simple sleep for compatibility
            # WHY: Simple time.sleep() is more reliable in headless mode than WebDriverWait
            # in some cases, and is sufficient when we know expected load time
            time.sleep(get_amazon_wait_seconds())
            
            # Find all product elements on the search results page
            products = self.driver.find_elements(By.XPATH, AMAZON_PRODUCT_XPATH)
            logger.info(f"Found {len(products)} products on Amazon")
            
            for product in products:
                try:
                    # Extract product title using fallback strategy
                    title = self._extract_title(product)
                    
                    # Skip products with no title
                    if title == "N/A":
                        continue
                    
                    # Extract price using multi-selector fallback strategy
                    price = self._extract_price(product)
                    
                    # Extract product link
                    try:
                        link_elem = product.find_element(By.XPATH, ".//h2/a | .//h3/a | .//a")
                        link = link_elem.get_attribute("href")
                    except Exception:
                        link = "N/A"
                    
                    results.append({
                        'platform': 'Amazon',
                        'product': title,
                        'price': price,
                        'link': link
                    })
                
                except Exception as e:
                    logger.debug(f"Error processing Amazon product: {e}")
                    continue
            
            logger.info(f"✓ Successfully scraped {len(results)} Amazon products")
            return results
        
        except Exception as e:
            logger.error(f"✗ Error scraping Amazon: {e}")
            return []
    
    def scrape_noon(self, search_query: str, debug: bool = False) -> list[dict[str, Any]]:
        """
        Scrape product prices from Noon for a given search query.

        WHY: Noon has stricter bot detection and requires careful timing.
        The increased wait times and page load timeout help avoid detection
        and ensure JavaScript-rendered content loads properly.

        Args:
            search_query: Product to search for (for example ``"laptop"``).
            debug: When True, log page size, selectors, and each card's raw price.

        Returns:
            Dicts with keys ``platform``, ``product``, ``price``, ``price_raw``,
            ``price_current``, ``price_original``, ``discount_percent``, and ``link``.
            ``price`` is the raw card text, matching older callers.
        """
        results = []
        
        try:
            # Construct Noon search URL. The query is percent-encoded.
            search_url = build_noon_search_url(self.market, search_query)
            
            logger.debug(f"Loading Noon URL: {search_url}")
            self.driver.get(search_url)
            
            # Wait for Noon's JavaScript to render products.
            # PRICE_TRACKER_NOON_WAIT_SECONDS defaults to 15 seconds.
            time.sleep(get_noon_wait_seconds())
            
            # Debug: Check if page loaded properly
            page_source = self.driver.page_source
            page_title = self.driver.title
            if debug:
                logger.info(f"🔍 DEBUG: Page Title: {page_title}")
                logger.info(f"🔍 DEBUG: Page Source Size: {len(page_source)} bytes")
            
            if "error" in page_title.lower() or len(page_source) < 10000:
                logger.warning(f"Possible page load issue - Title: {page_title}, Source length: {len(page_source)}")
            
            # Find all product elements on Noon search results page
            # Try primary selector first
            products = []
            selector_info = []
            
            try:
                products = self.driver.find_elements(By.XPATH, NOON_PRODUCT_XPATH)
                selector_info.append(f"Primary ({NOON_PRODUCT_XPATH}): {len(products)}")
                if debug:
                    logger.info(f"🔍 DEBUG: Primary selector found {len(products)} products")
            except Exception as e:
                selector_info.append(f"Primary selector failed: {type(e).__name__}")
                if debug:
                    logger.info(f"🔍 DEBUG: Primary selector failed - {type(e).__name__}")
            
            # Try alternative selectors if primary didn't find enough
            if len(products) < 5:
                alt_selectors = [
                    "//div[contains(@class, 'product')]",
                    "//article",
                    "//div[contains(@data-qa, 'product')]",
                ]
                
                for alt_sel in alt_selectors:
                    try:
                        alt_products = self.driver.find_elements(By.XPATH, alt_sel)
                        if alt_products:
                            selector_info.append(f"Alt ({alt_sel:50}): {len(alt_products)}")
                            if len(alt_products) > len(products):
                                products = alt_products
                                if debug:
                                    logger.info(f"🔍 DEBUG: Using alternative selector: {alt_sel}, found {len(alt_products)}")
                    except Exception:
                        pass
            
            if debug:
                logger.info(f"🔍 DEBUG: Selectors tried: {selector_info}")
            
            logger.info(f"Found {len(products)} products on Noon")
            
            for idx, product in enumerate(products):
                try:
                    # Extract product title using fallback strategy
                    title = self._extract_title(product)
                    
                    # Skip products with no title
                    if title == "N/A":
                        continue
                    
                    # Extract price using multi-selector fallback strategy
                    price_raw = self._extract_price(product, debug=debug)
                    
                    # Parse Noon price format into structured data
                    price_data = self._parse_noon_price(price_raw)
                    
                    if debug:
                        logger.info(f"🔍 DEBUG [{idx+1}]: Title='{title[:50]}...' Price='{price_raw}'")
                    
                    # Extract product link
                    try:
                        link_elem = product.find_element(By.XPATH, ".//a")
                        link = link_elem.get_attribute("href")
                    except Exception:
                        link = "N/A"
                    
                    results.append({
                        'platform': 'Noon',
                        'product': title,
                        'price': price_raw,
                        'price_raw': price_raw,
                        'price_current': price_data['current'],
                        'price_original': price_data['original'],
                        'discount_percent': price_data['discount_percent'],
                        'link': link
                    })
                
                except Exception as e:
                    logger.debug(f"Error processing Noon product: {e}")
                    if debug:
                        logger.info(f"🔍 DEBUG: Error on product {idx+1}: {e}")
                    continue
            
            logger.info(f"✓ Successfully scraped {len(results)} Noon products")
            return results
        
        except Exception as e:
            logger.error(f"✗ Error scraping Noon: {e}")
            return []
    
    def close(self) -> None:
        """
        Close the browser and clean up resources.

        WHY: Properly closing the browser prevents memory leaks and zombie processes.
        This should always be called when done scraping, ideally in a try/finally block.
        """
        try:
            if self.driver:
                self.driver.quit()
                logger.info("✓ Browser closed")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")
