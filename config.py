"""Markets, runtime settings, and product-URL canonicalization.

Amazon and Noon are supported in Saudi Arabia, the UAE, and Egypt.
Search URLs, Chrome options, and the CSV directory can be overridden with
environment variables. See the README for the full list.
"""

from __future__ import annotations

import logging
import os
from urllib.parse import quote_plus, urlparse, urlunparse

logger = logging.getLogger(__name__)

DEFAULT_MARKET = "Saudi Arabia"
DEFAULT_PRODUCT = "laptop"
DEFAULT_OUTPUT_DIR = "data"
DEFAULT_PAGE_LOAD_TIMEOUT = 15
DEFAULT_AMAZON_WAIT_SECONDS = 3
DEFAULT_NOON_WAIT_SECONDS = 15
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

AMAZON_MARKETS: dict[str, str] = {
    "Saudi Arabia": "https://www.amazon.sa",
    "UAE": "https://www.amazon.ae",
    "Egypt": "https://www.amazon.eg",
}

NOON_MARKETS: dict[str, str] = {
    "Saudi Arabia": "https://www.noon.com/saudi-en",
    "UAE": "https://www.noon.com/uae-en",
    "Egypt": "https://www.noon.com/egypt-en",
}

_FALSE_VALUES = {"0", "false", "no", "off"}


def normalize_url(url: str) -> str:
    """Give ``url`` an http(s) scheme and a ``www`` host prefix.

    A missing scheme becomes ``https``. An existing ``http`` or ``https``
    scheme is kept. Hosts that already start with ``www`` are left as they are.
    Path, query, and fragment are preserved.

    Examples:
        >>> normalize_url("amazon.com")
        'https://www.amazon.com'
        >>> normalize_url("https://amazon.com")
        'https://www.amazon.com'
    """
    url = url.strip()
    if not url:
        return url
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url

    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    hostname = parsed.hostname
    netloc = parsed.netloc
    if hostname and not hostname.lower().startswith("www."):
        index = netloc.lower().find(hostname.lower())
        if index != -1:
            netloc = f"{netloc[:index]}www.{netloc[index:]}"
    return urlunparse(parsed._replace(scheme=scheme, netloc=netloc))


def _path_parts(url: str) -> list[str]:
    return [part for part in urlparse(url).path.split("/") if part]


def get_canonical_noon_url(url: str) -> str | None:
    """Return the short product URL for a Noon product page.

    Noon product links look like ``/saudi-ar/<seo-text>/<sku>/p/`` plus tracking
    parameters. The canonical form is ``https://www.noon.com/<region>/<sku>/p/``.

    Args:
        url: A Noon URL, with or without a scheme.

    Returns:
        The canonical product URL, or ``None`` when ``url`` is not a product page.

    Example:
        ``https://www.noon.com/saudi-ar/long-seo-text/N38503505A/p/?utm_source=x``
        becomes ``https://www.noon.com/saudi-ar/N38503505A/p/``.
    """
    try:
        normalized = normalize_url(url)
        path_parts = _path_parts(normalized)
        if "p" not in path_parts:
            return None
        p_index = path_parts.index("p")
        if p_index == 0:
            return None
        sku = path_parts[p_index - 1]
        region = path_parts[0]
        if not sku or not region:
            return None
        return f"https://www.noon.com/{region}/{sku}/p/"
    except (IndexError, ValueError) as exc:
        logger.debug("Error parsing Noon URL: %s - URL: %s", exc, url)
        return None
    except Exception as exc:
        logger.debug("Unexpected error parsing Noon URL: %s - URL: %s", exc, url)
        return None


def get_canonical_amazon_url(url: str) -> str | None:
    """Return the short ``/dp/<asin>/`` URL for an Amazon product page.

    Accepts ``/dp/<asin>`` and ``/gp/product/<asin>`` links. Query parameters
    and extra path segments are dropped. Scheme and host are preserved, after
    :func:`normalize_url` has filled in a missing scheme or ``www`` prefix.

    Args:
        url: An Amazon URL, with or without a scheme.

    Returns:
        The canonical product URL, or ``None`` when no ASIN is present.
    """
    try:
        normalized = normalize_url(url)
        parsed = urlparse(normalized)
        path_parts = _path_parts(normalized)
        asin = _amazon_asin(path_parts)
        if not asin or not parsed.netloc:
            return None
        return f"{parsed.scheme}://{parsed.netloc}/dp/{asin}/"
    except (IndexError, ValueError) as exc:
        logger.debug("Error parsing Amazon URL: %s - URL: %s", exc, url)
        return None
    except Exception as exc:
        logger.debug("Unexpected error parsing Amazon URL: %s - URL: %s", exc, url)
        return None


def _amazon_asin(path_parts: list[str]) -> str | None:
    if "dp" in path_parts:
        dp_index = path_parts.index("dp")
        if dp_index + 1 < len(path_parts):
            return path_parts[dp_index + 1]
    if "gp" in path_parts and "product" in path_parts:
        product_index = path_parts.index("product")
        if product_index + 1 < len(path_parts):
            return path_parts[product_index + 1]
    return None


def _hostname(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def is_noon_url(url: str) -> bool:
    """Return True when ``url`` points at noon.com."""
    host = _hostname(normalize_url(url))
    return host == "noon.com" or host.endswith(".noon.com")


def is_amazon_url(url: str) -> bool:
    """Return True when ``url`` points at an Amazon host.

    Matches ``amazon.sa``, ``amazon.co.uk``, ``www.amazon.com``, and similar
    hosts. A name such as ``notamazon.com`` does not match.
    """
    host = _hostname(normalize_url(url))
    return "amazon" in host.split(".")


def get_canonical_product_url(url: str) -> str | None:
    """Detect Amazon or Noon and return that store's canonical product URL.

    Args:
        url: Product URL from either supported store.

    Returns:
        The canonical URL, or ``None`` when the store or product id is unknown.

    Example:
        >>> get_canonical_product_url("amazon.sa/some/messy/url/dp/12345/")
        'https://www.amazon.sa/dp/12345/'
    """
    if not url or not str(url).strip():
        return None
    normalized = normalize_url(url)
    if is_noon_url(normalized):
        return get_canonical_noon_url(normalized)
    if is_amazon_url(normalized):
        return get_canonical_amazon_url(normalized)
    logger.warning("Unsupported store domain: %s", urlparse(normalized).netloc)
    return None


def market_base_url(markets: dict[str, str], market: str) -> str:
    """Return the base URL for ``market``, or the Saudi Arabia URL.

    Matching ignores case and surrounding whitespace.
    """
    cleaned = market.strip()
    if cleaned in markets:
        return markets[cleaned]
    folded = {name.casefold(): base for name, base in markets.items()}
    match = folded.get(cleaned.casefold())
    if match:
        return match
    logger.warning("Unknown market %r; using %s", market, DEFAULT_MARKET)
    return markets[DEFAULT_MARKET]


def build_amazon_search_url(market: str, search_query: str) -> str:
    """Build an Amazon search URL. The query is percent-encoded."""
    base = market_base_url(AMAZON_MARKETS, market)
    return f"{base}/s?k={quote_plus(search_query)}"


def build_noon_search_url(market: str, search_query: str) -> str:
    """Build a Noon search URL. The query is percent-encoded."""
    base = market_base_url(NOON_MARKETS, market)
    return f"{base}/search?q={quote_plus(search_query)}"


def _env_int(name: str, default: int, minimum: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        logger.warning("Invalid %s=%r; using %s", name, raw, default)
        return default
    if value < minimum:
        logger.warning("Invalid %s=%r; using %s", name, raw, default)
        return default
    return value


def get_headless() -> bool:
    """Return whether Chrome should run headless.

    ``PRICE_TRACKER_HEADLESS`` defaults to on. ``0``, ``false``, ``no``, and
    ``off`` show the browser window.
    """
    raw = os.environ.get("PRICE_TRACKER_HEADLESS", "1").strip().lower()
    return raw not in _FALSE_VALUES


def get_page_load_timeout() -> int:
    """Seconds Selenium waits for a page load before raising."""
    return _env_int(
        "PRICE_TRACKER_PAGE_LOAD_TIMEOUT",
        DEFAULT_PAGE_LOAD_TIMEOUT,
        minimum=1,
    )


def get_amazon_wait_seconds() -> int:
    """Seconds to wait after an Amazon search page loads."""
    return _env_int(
        "PRICE_TRACKER_AMAZON_WAIT_SECONDS",
        DEFAULT_AMAZON_WAIT_SECONDS,
        minimum=0,
    )


def get_noon_wait_seconds() -> int:
    """Seconds to wait after a Noon search page loads."""
    return _env_int(
        "PRICE_TRACKER_NOON_WAIT_SECONDS",
        DEFAULT_NOON_WAIT_SECONDS,
        minimum=0,
    )


def get_user_agent() -> str:
    """User-Agent string Chrome sends. Blank values use the built-in default."""
    raw = os.environ.get("PRICE_TRACKER_USER_AGENT", "").strip()
    return raw or DEFAULT_USER_AGENT


def get_output_dir() -> str:
    """Directory where CSV exports are written."""
    raw = os.environ.get("PRICE_TRACKER_OUTPUT_DIR", "").strip()
    return raw or DEFAULT_OUTPUT_DIR


def get_default_market() -> str:
    """Market used by ``run_scraper.py`` when ``PRICE_TRACKER_MARKET`` is unset."""
    raw = os.environ.get("PRICE_TRACKER_MARKET", "").strip()
    return raw or DEFAULT_MARKET


def get_default_product() -> str:
    """Query used by ``run_scraper.py`` when ``PRICE_TRACKER_PRODUCT`` is unset."""
    raw = os.environ.get("PRICE_TRACKER_PRODUCT", "").strip()
    return raw or DEFAULT_PRODUCT
