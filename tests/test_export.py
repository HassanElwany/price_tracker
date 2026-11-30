"""Offline tests for CSV export and the interactive input helper."""

import csv

from browser import AMAZON_MARKETS, NOON_MARKETS, parse_noon_price
from main import get_user_input, result_price_label, save_results


def test_browser_reexports_market_tables_and_parser():
    assert set(AMAZON_MARKETS) == set(NOON_MARKETS) == {"Saudi Arabia", "UAE", "Egypt"}
    assert parse_noon_price("2,099")["current"] == 2099


def test_get_user_input_strips_values(monkeypatch):
    answers = iter(["  UAE  ", "  phone  "])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    assert get_user_input() == ("UAE", "phone")


def test_get_user_input_rejects_blank_fields(monkeypatch):
    answers = iter(["Saudi Arabia", "   "])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    assert get_user_input() == (None, None)


def test_result_price_label_prefers_the_parsed_noon_price():
    assert result_price_label({"price_current": 4099, "price": "4,099\n5,899"}) == "4099"
    assert result_price_label({"price_current": "N/A", "price": "4,099\n5,899"}) == "4,099 5,899"
    assert result_price_label({"price": "1,299"}) == "1,299"
    assert result_price_label({}) == "N/A"


def test_save_results_writes_amazon_and_noon_rows(tmp_path):
    rows = [
        {
            "platform": "Amazon",
            "product": "Example Laptop",
            "price": "1,299",
            "link": "https://www.amazon.sa/dp/B00TEST1234/",
        },
        {
            "platform": "Noon",
            "product": "هاتف تجريبي",
            "price": "999\n1,299\n23% OFF",
            "price_raw": "999\n1,299\n23% OFF",
            "price_current": 999,
            "price_original": 1299,
            "discount_percent": 23,
            "link": "https://www.noon.com/saudi-en/example/N1/p/",
        },
    ]

    path = save_results(rows, output_dir=str(tmp_path / "nested" / "out"))
    assert path is not None
    assert path.startswith(str(tmp_path / "nested" / "out"))
    assert path.endswith(".csv")

    with open(path, encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle))

    assert list(saved[0].keys()) == [
        "Platform",
        "Product",
        "Price Current (SAR)",
        "Price Original (SAR)",
        "Discount %",
        "Price Raw",
        "Link",
    ]
    assert saved[0]["Platform"] == "Amazon"
    assert saved[0]["Price Current (SAR)"] == "1,299"
    assert saved[0]["Price Original (SAR)"] == ""
    assert saved[0]["Price Raw"] == "1,299"
    assert saved[1]["Product"] == "هاتف تجريبي"
    assert saved[1]["Price Current (SAR)"] == "999"
    assert saved[1]["Price Original (SAR)"] == "1299"
    assert saved[1]["Discount %"] == "23"
    assert saved[1]["Price Raw"] == "999\n1,299\n23% OFF"


def test_save_results_empty_input_returns_none(tmp_path):
    assert save_results([], output_dir=str(tmp_path)) is None
    assert list(tmp_path.iterdir()) == []


def test_save_results_uses_the_output_dir_env(monkeypatch, tmp_path):
    monkeypatch.setenv("PRICE_TRACKER_OUTPUT_DIR", str(tmp_path))
    path = save_results(
        [{"platform": "Amazon", "product": "Cable", "price": "25", "link": "n/a"}]
    )
    assert path is not None
    assert str(tmp_path) in path
