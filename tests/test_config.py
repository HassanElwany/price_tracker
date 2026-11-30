"""Offline tests for URL helpers, search URLs, and environment settings."""

import pytest

from config import (
    DEFAULT_USER_AGENT,
    build_amazon_search_url,
    build_noon_search_url,
    get_amazon_wait_seconds,
    get_canonical_amazon_url,
    get_canonical_noon_url,
    get_canonical_product_url,
    get_default_market,
    get_default_product,
    get_headless,
    get_noon_wait_seconds,
    get_output_dir,
    get_page_load_timeout,
    get_user_agent,
    normalize_url,
)


def test_normalize_url_examples():
    assert normalize_url("amazon.com") == "https://www.amazon.com"
    assert normalize_url("https://amazon.com") == "https://www.amazon.com"
    assert normalize_url("https://www.amazon.sa/s?k=laptop") == "https://www.amazon.sa/s?k=laptop"


def test_normalize_url_is_idempotent_and_keeps_the_query():
    once = normalize_url("amazon.sa/dp/B00TEST1234/ref=sr?utm=1")
    assert once == "https://www.amazon.sa/dp/B00TEST1234/ref=sr?utm=1"
    assert normalize_url(once) == once


def test_normalize_url_preserves_http_and_host_case():
    assert normalize_url("HTTP://AMAZON.SA/dp/ABC") == "http://www.AMAZON.SA/dp/ABC"
    assert normalize_url("") == ""


def test_noon_canonical_url_drops_seo_text_and_tracking():
    raw = "https://www.noon.com/saudi-ar/long-seo-text/N38503505A/p/?utm_source=newsletter"
    assert get_canonical_noon_url(raw) == "https://www.noon.com/saudi-ar/N38503505A/p/"
    assert get_canonical_noon_url("https://www.noon.com/saudi-en/search?q=laptop") is None
    assert get_canonical_noon_url("https://www.noon.com/p/") is None


def test_amazon_canonical_url_supports_dp_and_gp_product():
    messy = "https://www.amazon.sa/Pragmatic-Programmer/dp/9353949432/ref=sr_1_1?utm=1"
    assert get_canonical_amazon_url(messy) == "https://www.amazon.sa/dp/9353949432/"
    gp = "https://www.amazon.eg/gp/product/B00TEST1234/"
    assert get_canonical_amazon_url(gp) == "https://www.amazon.eg/dp/B00TEST1234/"
    assert get_canonical_amazon_url("https://www.amazon.sa/s?k=laptop") is None


def test_get_canonical_product_url_dispatches_by_store():
    assert (
        get_canonical_product_url("amazon.sa/some/messy/url/dp/12345/")
        == "https://www.amazon.sa/dp/12345/"
    )
    uk = "https://amazon.co.uk/Some-Title/dp/B00ABCDEF1/ref=sr"
    assert get_canonical_product_url(uk) == "https://www.amazon.co.uk/dp/B00ABCDEF1/"
    assert get_canonical_product_url("https://notamazon.com/dp/B00TEST1234") is None
    assert get_canonical_product_url("https://example.com/p/1") is None
    assert get_canonical_product_url("") is None
    assert get_canonical_product_url("   ") is None


def test_search_urls_encode_the_query_and_select_the_market():
    assert build_amazon_search_url("Saudi Arabia", "laptop") == (
        "https://www.amazon.sa/s?k=laptop"
    )
    assert build_amazon_search_url("uae", "phone case") == (
        "https://www.amazon.ae/s?k=phone+case"
    )
    assert build_noon_search_url("Egypt", "a&b") == (
        "https://www.noon.com/egypt-en/search?q=a%26b"
    )
    assert build_amazon_search_url("Jordan", "laptop") == (
        "https://www.amazon.sa/s?k=laptop"
    )
    assert build_noon_search_url("", "laptop") == (
        "https://www.noon.com/saudi-en/search?q=laptop"
    )


def test_headless_defaults_on_and_accepts_common_off_switches(monkeypatch):
    monkeypatch.delenv("PRICE_TRACKER_HEADLESS", raising=False)
    assert get_headless() is True
    for value in ("0", "false", "False", "no", "off"):
        monkeypatch.setenv("PRICE_TRACKER_HEADLESS", value)
        assert get_headless() is False


def test_timeout_and_waits_fall_back_when_invalid(monkeypatch):
    monkeypatch.delenv("PRICE_TRACKER_PAGE_LOAD_TIMEOUT", raising=False)
    monkeypatch.delenv("PRICE_TRACKER_AMAZON_WAIT_SECONDS", raising=False)
    monkeypatch.delenv("PRICE_TRACKER_NOON_WAIT_SECONDS", raising=False)
    assert get_page_load_timeout() == 15
    assert get_amazon_wait_seconds() == 3
    assert get_noon_wait_seconds() == 15

    monkeypatch.setenv("PRICE_TRACKER_PAGE_LOAD_TIMEOUT", "abc")
    assert get_page_load_timeout() == 15
    monkeypatch.setenv("PRICE_TRACKER_PAGE_LOAD_TIMEOUT", "0")
    assert get_page_load_timeout() == 15
    monkeypatch.setenv("PRICE_TRACKER_PAGE_LOAD_TIMEOUT", "30")
    assert get_page_load_timeout() == 30
    monkeypatch.setenv("PRICE_TRACKER_NOON_WAIT_SECONDS", "0")
    assert get_noon_wait_seconds() == 0
    monkeypatch.setenv("PRICE_TRACKER_AMAZON_WAIT_SECONDS", "-1")
    assert get_amazon_wait_seconds() == 3


def test_string_settings_use_defaults_when_blank(monkeypatch):
    monkeypatch.delenv("PRICE_TRACKER_MARKET", raising=False)
    monkeypatch.delenv("PRICE_TRACKER_PRODUCT", raising=False)
    monkeypatch.delenv("PRICE_TRACKER_OUTPUT_DIR", raising=False)
    monkeypatch.delenv("PRICE_TRACKER_USER_AGENT", raising=False)
    assert get_default_market() == "Saudi Arabia"
    assert get_default_product() == "laptop"
    assert get_output_dir() == "data"
    assert get_user_agent() == DEFAULT_USER_AGENT

    monkeypatch.setenv("PRICE_TRACKER_MARKET", "  UAE  ")
    monkeypatch.setenv("PRICE_TRACKER_PRODUCT", "  mouse  ")
    monkeypatch.setenv("PRICE_TRACKER_OUTPUT_DIR", "  exports  ")
    monkeypatch.setenv("PRICE_TRACKER_USER_AGENT", "  CustomAgent/1  ")
    assert get_default_market() == "UAE"
    assert get_default_product() == "mouse"
    assert get_output_dir() == "exports"
    assert get_user_agent() == "CustomAgent/1"

    monkeypatch.setenv("PRICE_TRACKER_USER_AGENT", "   ")
    assert get_user_agent() == DEFAULT_USER_AGENT
