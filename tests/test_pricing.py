"""Offline tests for Noon price parsing."""

import pytest

from pricing import parse_noon_price


@pytest.mark.parametrize(
    ("raw", "current", "original", "discount"),
    [
        ("4,099\n5,899\n30% OFF", 4099, 5899, 30),
        ("1,789\n1,989\n10% OFF", 1789, 1989, 10),
        ("2,699\n4,799\n43% OFF", 2699, 4799, 43),
        ("2,099", 2099, "N/A", "N/A"),
        ("1,899\n2,299\n17% OFF\nOnly 3 left in stock", 1899, 2299, 17),
    ],
)
def test_documented_noon_examples(raw, current, original, discount):
    assert parse_noon_price(raw) == {
        "current": current,
        "original": original,
        "discount_percent": discount,
    }


def test_sample_card_ignores_rank_and_delivery_text():
    raw = "\n4,099\n5,899\n30% OFF\n#2 in Notebook Laptops\nFree Delivery"
    parsed = parse_noon_price(raw)
    assert parsed["current"] == 4099
    assert parsed["original"] == 5899
    assert parsed["discount_percent"] == 30


def test_higher_price_listed_first_still_uses_the_lower_as_current():
    parsed = parse_noon_price("5,899\n4,099\n30% OFF")
    assert parsed["current"] == 4099
    assert parsed["original"] == 5899
    assert parsed["discount_percent"] == 30


def test_discount_is_calculated_when_the_card_has_no_off_label():
    parsed = parse_noon_price("4,099\n5,899")
    assert parsed["current"] == 4099
    assert parsed["original"] == 5899
    assert parsed["discount_percent"] == round(((5899 - 4099) / 5899) * 100)


def test_explicit_zero_discount_is_kept():
    parsed = parse_noon_price("100\n150\n0% OFF")
    assert parsed["current"] == 100
    assert parsed["original"] == 150
    assert parsed["discount_percent"] == 0


def test_explicit_discount_wins_over_the_calculated_one():
    parsed = parse_noon_price("80\n100\n15% OFF")
    assert parsed == {"current": 80, "original": 100, "discount_percent": 15}


def test_equal_prices_report_a_zero_discount():
    assert parse_noon_price("200\n200") == {
        "current": 200,
        "original": 200,
        "discount_percent": 0,
    }


def test_currency_labels_and_large_grouped_amounts():
    assert parse_noon_price("SAR 1,899\n2,299 SAR\n17% off")["current"] == 1899
    assert parse_noon_price("123,456")["current"] == 123456
    assert parse_noon_price("100,000")["current"] == 100000


@pytest.mark.parametrize("raw", [None, "", "N/A", "   ", "Free Delivery", "12,34", "1,000,000", "50"])
def test_missing_or_rejected_prices(raw):
    assert parse_noon_price(raw) == {
        "current": "N/A",
        "original": "N/A",
        "discount_percent": "N/A",
    }


def test_discount_only_line_keeps_the_percent():
    parsed = parse_noon_price("30%OFF")
    assert parsed["current"] == "N/A"
    assert parsed["discount_percent"] == 30


def test_boundary_amounts():
    assert parse_noon_price("51")["current"] == 51
    assert parse_noon_price("999,999")["current"] == 999999
