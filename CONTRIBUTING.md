# Contributing

Thanks for taking a look at the price tracker. The project compares prices on
Amazon and Noon in Saudi Arabia, the UAE, and Egypt, and writes the rows to CSV.

## Setup

Python 3.10 or newer and Google Chrome or Chromium are required for a live scrape.
The test suite does not start a browser.

```bash
git clone https://github.com/HassanElwany/price_tracker.git
cd price_tracker
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

On Windows, activate the environment with `.venv\Scripts\activate`.

## Tests

```bash
pytest
```

`pytest` runs the offline suite in `tests/`. Those tests cover Noon price
parsing, Amazon and Noon URL canonicalization, search-URL encoding, environment
settings, prompts, and CSV export.

The `test_*.py` files in the repository root are manual live scripts. They open
Chrome and load Amazon or Noon, so leave them out of the default suite. Run one
directly when you are checking a selector against the live site:

```bash
python test_noon_debug.py
python find_noon_selectors.py
```

## Changing selectors

Amazon and Noon change their markup. Product cards are found with
`AMAZON_PRODUCT_XPATH` and `NOON_PRODUCT_XPATH` in `browser.py`. Price and title
fallbacks live in `PriceScraper._extract_price` and `PriceScraper._extract_title`.

`find_noon_selectors.py` and `debug_noon.py` print which XPath expressions match
the current Noon page. `DEBUG_QUICK_START.md` and `NOON_DEBUG_GUIDE.md` walk
through that process. Wait times and the browser user-agent are the environment
variables documented in the README (`PRICE_TRACKER_NOON_WAIT_SECONDS`,
`PRICE_TRACKER_USER_AGENT`, and the rest).

## Pull requests

1. Branch from `main`.
2. Keep the change focused on price tracking for the supported stores.
3. Add or update an offline test when you change parsing, URL building, settings, or CSV output.
4. Run `pytest` before opening the pull request.
5. Describe what you checked. If you ran a live scrape, say which market and query you used.

## Secrets and scraped data

Do not commit API keys, passwords, cookies, or `.env` files. New CSV exports
under `data/results_*.csv` are gitignored. The two sample files already in
`data/` are public catalog snapshots; avoid adding exports that contain anything
other than public product text.
