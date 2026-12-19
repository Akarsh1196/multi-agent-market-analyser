from types import SimpleNamespace

import pandas as pd
import pytest

from tools import fundamentals


def fetch(monkeypatch, info, table=None):
    stock = SimpleNamespace(info=info, financials=pd.DataFrame() if table is None else table)
    monkeypatch.setattr(fundamentals.yf, "Ticker", lambda ticker: stock)
    return fundamentals.get_fundamentals("FAKE.NS")


def test_numbers_are_read_and_missing_ones_are_listed(monkeypatch):
    info = {"trailingPE": 20, "forwardPE": "Infinity", "debtToEquity": 50, "grossMargins": 0.0,
            "mostRecentQuarter": 0, "currency": "INR", "financialCurrency": "USD", "sector": "Technology"}
    data = fetch(monkeypatch, info)["data"]
    assert data["metrics"]["pe_trailing"] == 20
    assert data["metrics"]["debt_to_equity"] == 0.5
    assert {"pe_forward", "gross_margin", "revenue"} <= set(data["missing"])
    assert "pe_trailing" not in data["missing"]
    assert data["latest_quarter"] == "1970-01-01"
    assert (data["price_currency"], data["report_currency"]) == ("INR", "USD")
    assert data["sector"] == "Technology"


def test_real_zero_is_not_treated_as_missing(monkeypatch):
    data = fetch(monkeypatch, {"totalDebt": 0})["data"]
    assert data["metrics"]["total_debt"] == 0 and "total_debt" not in data["missing"]


def test_years_are_oldest_first_and_empty_years_are_dropped(monkeypatch):
    days = pd.to_datetime(["2026-03-31", "2025-03-31", "2024-03-31"])
    table = pd.DataFrame([[200.0, 100.0, None]], index=["Total Revenue"], columns=days)
    assert fetch(monkeypatch, {}, table)["data"]["years"] == [
        {"year_end": "2025-03-31", "revenue": 100.0, "net_income": None},
        {"year_end": "2026-03-31", "revenue": 200.0, "net_income": None},
    ]


def test_nothing_found_is_a_clear_error(monkeypatch):
    answer = fetch(monkeypatch, {})
    assert answer["ok"] is False and "not enough data" in answer["error"]
