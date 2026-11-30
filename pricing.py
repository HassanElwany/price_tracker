"""Parse Noon price text into current price, original price, and discount."""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Noon cards mix prices with rankings such as "#2". Values at or below this
# floor, and at or above one million, are treated as non-prices.
MIN_PRICE = 50
MAX_PRICE = 1_000_000

_DISCOUNT_RE = re.compile(r"(\d+)\s*%\s*OFF", re.IGNORECASE)
_PRICE_RE = re.compile(
    r"^\s*(?:(?:SAR|AED|EGP)\s+)?"
    r"(\d{1,3}(?:,\d{3})+|\d+)"
    r"(?:\s*(?:SAR|AED|EGP))?\s*$",
    re.IGNORECASE,
)


def parse_noon_price(price_string: str | None) -> dict[str, int | str]:
    """Split a Noon price blob into current, original, and discount percent.

    Noon often returns the selling price, the previous price, and a discount
    on separate lines, then ranking or delivery text::

        4,099
        5,899
        30% OFF
        #2 in Notebook Laptops
        Free Delivery

    The lower of the first two prices is the current price. When both prices
    are present and the text has no ``% OFF`` value, the discount is
    calculated and rounded to the nearest integer. A line is a price only
    when it is a whole amount, optionally labeled SAR, AED, or EGP.
    Thousand separators are allowed (``4,099`` and ``123,456``).

    Args:
        price_string: Raw text from a Noon product card, or ``None``.

    Returns:
        Dict with ``current``, ``original``, and ``discount_percent``.
        Missing values are ``"N/A"``. Parsed prices and discounts are ints.
    """
    result: dict[str, int | str] = {
        "current": "N/A",
        "original": "N/A",
        "discount_percent": "N/A",
    }
    if not price_string or price_string == "N/A":
        return result

    numbers: list[int] = []
    discount: int | None = None

    try:
        lines = [line.strip() for line in str(price_string).splitlines() if line.strip()]
        for line in lines:
            price_match = _PRICE_RE.match(line)
            if price_match:
                parsed = int(price_match.group(1).replace(",", ""))
                if MIN_PRICE < parsed < MAX_PRICE and len(numbers) < 2:
                    numbers.append(parsed)
                continue

            discount_match = _DISCOUNT_RE.search(line)
            if discount_match and discount is None:
                discount = int(discount_match.group(1))

        if len(numbers) >= 2:
            current, original = sorted(numbers[:2])
            result["current"] = current
            result["original"] = original
        elif len(numbers) == 1:
            result["current"] = numbers[0]

        if discount is not None:
            result["discount_percent"] = discount
        elif result["current"] != "N/A" and result["original"] != "N/A":
            original = int(result["original"])
            current = int(result["current"])
            if original:
                result["discount_percent"] = round(
                    ((original - current) / original) * 100
                )
    except (TypeError, ValueError) as exc:
        logger.debug("Error parsing Noon price: %s", exc)

    return result
