# Price Tracker

[![Tests](https://github.com/HassanElwany/price_tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/HassanElwany/price_tracker/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Price Tracker searches Amazon and Noon and writes the products it finds to a timestamped CSV file. It covers three storefronts:

| Market | Amazon | Noon |
| --- | --- | --- |
| Saudi Arabia | amazon.sa | noon.com/saudi-en |
| UAE | amazon.ae | noon.com/uae-en |
| Egypt | amazon.eg | noon.com/egypt-en |

A market name outside that list uses the Saudi Arabia sites. Names are matched without case sensitivity, so `uae` and `UAE` both open the UAE storefronts.

The scraper reads the first search-results page in a headless Chrome window. Amazon rows keep the price text shown on the page. Noon rows are parsed into a current price, an original price, and a discount percent.

## Features

- Search Amazon and Noon for one product query.
- Saudi Arabia, UAE, and Egypt storefronts, with Saudi Arabia as the fallback.
- Noon price parsing for amounts such as `4,099`, including the previous price and `% OFF` when the card shows them.
- CSV export with a timestamped filename.
- Canonical product URLs for messy Amazon and Noon links (`config.py`), for comparing or deduplicating URLs.
- Manual debug scripts for when Noon or Amazon change their HTML.

## Requirements

- Python 3.10 or newer
- Google Chrome or Chromium
- Selenium 4.6 or newer, which downloads a matching ChromeDriver through Selenium Manager

Amazon and Noon can change their HTML or refuse automated browsers. When a run comes back empty, the debug scripts below are the place to look.

## Quick start

```bash
git clone https://github.com/HassanElwany/price_tracker.git
cd price_tracker
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On Windows, activate the environment with `.venv\Scripts\activate`.

`python main.py` asks for a market and a product, scrapes Amazon and then Noon, prints the first five rows, and saves every row:

```text
Enter market (e.g., Saudi Arabia, UAE): Saudi Arabia
Enter product to search (e.g., laptop, phone): laptop
```

The CSV is written to `data/results_YYYYMMDD_HHMMSS.csv`.

Install the package and the same entry point is on your `PATH`:

```bash
pip install -e .
price-tracker
```

### Noon-only run

`run_scraper.py` scrapes Noon and skips Amazon. It defaults to Saudi Arabia and the query `laptop`.

```bash
python run_scraper.py
PRICE_TRACKER_MARKET=UAE PRICE_TRACKER_PRODUCT="wireless mouse" python run_scraper.py
```

The installed command for that script is `price-tracker-noon`.

### Use it as a library

```python
from browser import PriceScraper

scraper = PriceScraper("Saudi Arabia")
try:
    amazon_rows = scraper.scrape_amazon("laptop")
    noon_rows = scraper.scrape_noon("laptop")
finally:
    scraper.close()

for row in noon_rows:
    print(row["product"])
    print(" ", row["price_current"], "was", row["price_original"])
    print(" ", row["discount_percent"], "% off")
```

Noon price text can also be parsed on its own:

```python
from pricing import parse_noon_price

parse_noon_price("4,099\n5,899\n30% OFF\n#2 in Notebook Laptops\nFree Delivery")
# {'current': 4099, 'original': 5899, 'discount_percent': 30}
```

And product links can be shortened to a stable form:

```python
from config import get_canonical_product_url

get_canonical_product_url(
    "https://www.noon.com/saudi-ar/long-seo-text/N38503505A/p/?utm_source=newsletter"
)
# 'https://www.noon.com/saudi-ar/N38503505A/p/'

get_canonical_product_url(
    "https://www.amazon.sa/Some-Title/dp/9353949432/ref=sr_1_1?utm=1"
)
# 'https://www.amazon.sa/dp/9353949432/'
```

`get_canonical_product_url` returns `None` for search pages and for stores other than Amazon and Noon. The scraper stores the link the page returned; it does not rewrite links in the CSV.

## What a row contains

Amazon rows:

| Key | Meaning |
| --- | --- |
| `platform` | `Amazon` |
| `product` | Title text, or `N/A` when no title was found (those cards are skipped) |
| `price` | Price text from the page, or `N/A` |
| `link` | Product URL, or `N/A` |

Noon rows:

| Key | Meaning |
| --- | --- |
| `platform` | `Noon` |
| `product` | Title text |
| `price` | Same raw card text as `price_raw`, kept so older scripts that read `price` still work |
| `price_raw` | Card text before parsing |
| `price_current` | Selling price as an int, or `N/A` |
| `price_original` | Previous price as an int, or `N/A` |
| `discount_percent` | Percent from a `% OFF` label, or a rounded percent computed from the two prices, or `N/A` |
| `link` | Product URL, or `N/A` |

The parser treats the lower of the first two prices as the current price. It keeps amounts greater than 50 and below 1,000,000, so a ranking such as `#2` is not stored as a price. A line counts as a price when it is a whole number with optional thousands separators, optionally labeled `SAR`, `AED`, or `EGP`.

### CSV columns

`save_results` writes these columns, in this order:

1. Platform
2. Product
3. Price Current (SAR)
4. Price Original (SAR)
5. Discount %
6. Price Raw
7. Link

For Amazon, the current-price and raw-price columns both receive the page's price text. Original price and discount are left blank. For Noon, the parsed fields are written, and the raw card text is kept in Price Raw.

`data/results_20260215_122056.csv` and `data/results_20260215_122448.csv` are sample Noon exports from a laptop search on 15 February 2026. New files matching `data/results_*.csv` are gitignored.

## Configuration

Settings are environment variables. Unset variables keep the behavior below.

| Variable | Default | Used for |
| --- | --- | --- |
| `PRICE_TRACKER_MARKET` | `Saudi Arabia` | Market for `run_scraper.py` |
| `PRICE_TRACKER_PRODUCT` | `laptop` | Search text for `run_scraper.py` |
| `PRICE_TRACKER_OUTPUT_DIR` | `data` | Directory for CSV files. Relative paths are based on the current working directory. |
| `PRICE_TRACKER_HEADLESS` | `1` | `0`, `false`, `no`, or `off` shows the Chrome window |
| `PRICE_TRACKER_PAGE_LOAD_TIMEOUT` | `15` | Page-load timeout in seconds. Values below 1 are ignored. |
| `PRICE_TRACKER_AMAZON_WAIT_SECONDS` | `3` | Pause after the Amazon results page loads |
| `PRICE_TRACKER_NOON_WAIT_SECONDS` | `15` | Pause after the Noon results page loads. Noon's results are rendered by JavaScript, so this pause is longer. |
| `PRICE_TRACKER_USER_AGENT` | A desktop Chrome 120 user-agent | Value sent as Chrome's user-agent |

Example:

```bash
PRICE_TRACKER_HEADLESS=0 PRICE_TRACKER_NOON_WAIT_SECONDS=25 python test_noon_debug.py
```

## Project structure

```text
price_tracker/
├── main.py                    # Interactive Amazon + Noon run
├── run_scraper.py             # Noon-only run (price-tracker-noon)
├── browser.py                 # Selenium scraper
├── pricing.py                 # Noon price parser
├── config.py                  # Markets, environment settings, URL helpers
├── tests/                     # Offline pytest suite
├── debug_noon.py              # Save Noon HTML and try selectors
├── find_noon_selectors.py     # Compare Noon product XPath expressions
├── quick_debug.py             # Short Noon page inspection
├── test_scraper.py            # Manual live scrape of both stores
├── test_noon_debug.py         # Manual Noon scrape with debug logs
├── test_final.py              # Manual end-to-end scrape and CSV write
├── test_xpath.py              # Manual Amazon title-selector check
├── data/                      # CSV output and two sample exports
├── DEBUG_QUICK_START.md       # Short selector-repair notes
├── NOON_DEBUG_GUIDE.md        # Longer Noon debugging notes
├── PRICE_PARSING_IMPLEMENTATION.md
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── Pipfile / Pipfile.lock     # Optional pipenv files; they request Python 3.14
├── CONTRIBUTING.md
└── LICENSE
```

The root `test_*.py` scripts are live checks. `pytest` does not collect them. `Pipfile` is optional; the pip install above is the setup this repository tests.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The suite in `tests/` covers price parsing, URL canonicalization, search-URL encoding, environment variables, prompts, and CSV writing. It does not open a network connection or start Chrome. GitHub Actions runs it on Python 3.10 and 3.12.

See [CONTRIBUTING.md](CONTRIBUTING.md) for selector updates and pull requests.

## Scope

This repository is a local browser scraper and a set of URL helpers.

- Each run reads the first results page that Chrome loads. It does not follow pagination.
- Titles and prices come from a stack of XPath and CSS fallbacks in `browser.py`. When a site redesigns a page, those selectors need an update. The debug scripts exist for that.
- Noon's parsed prices are a best effort on the card text. Amazon prices stay as text because the Amazon page does not use the Noon multi-line layout.
- The tool talks to public search pages through Chrome. It is a personal project, and the stores' own terms apply to automated access.

## Author

Hassan Elwany, a Python automation and API developer in Riyadh.

## License

MIT. Copyright 2026 Hassan Elwany. See [LICENSE](LICENSE).
