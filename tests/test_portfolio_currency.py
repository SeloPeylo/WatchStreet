"""Portfolio totals and weights in one currency; what cannot be converted is named, not guessed."""

from datetime import date, timedelta

import pytest
from sqlalchemy import delete, event, select

from watchstreet.analysis.portfolio import position_weights
from watchstreet.config import load_settings
from watchstreet.models import Decision, Holding, MacroPoint, Stock
from watchstreet.services.fx import Rates, load_rates
from watchstreet.services.portfolio import HoldingRow, valuation

DAY = date(2026, 6, 1)
LATER = DAY + timedelta(days=30)


@pytest.fixture
def rated(session):
    session.execute(delete(MacroPoint))
    for series, day, value in (
        ("DEXUSEU", DAY, 1.25),
        ("DEXCAUS", DAY, 1.6),
        ("DEXUSEU", LATER, 1.0),
    ):
        session.add(MacroPoint(series=series, day=day, value=value))
    session.flush()
    return session


def _row(symbol: str, currency: str, value: float | None) -> HoldingRow:
    stock = Stock(symbol=symbol, name=symbol, currency=currency)
    return HoldingRow(Holding(stock=stock, quantity=1, avg_price=1), value, value, None, None, None)


def _sale(currency: str, realized: float | None, day: date) -> Decision:
    stock = Stock(symbol=f"X{currency}", name="x", currency=currency)
    snapshot = {} if realized is None else {"realized": realized}
    return Decision(stock=stock, kind="sell", day=day, snapshot=snapshot)


def test_mixed_currencies_are_converted_before_they_are_added(rated):
    rows = [_row("U", "USD", 125.0), _row("C", "CAD", 160.0), _row("E", "EUR", 20.0)]
    result = valuation(rated, rows, [], "EUR", DAY)
    assert result.total == pytest.approx(200.0)  # 100 + 80 + 20, not 305
    assert result.weights == pytest.approx([0.5, 0.4, 0.1])
    assert result.rates_as_of == DAY and result.excluded == []
    in_usd = valuation(rated, rows, [], "USD", DAY)
    assert in_usd.total == pytest.approx(250.0)
    assert in_usd.weights == pytest.approx(result.weights)


def test_missing_rate_or_price_is_named_and_makes_weights_unknown(rated):
    rows = [_row("U", "USD", 125.0), _row("G", "GBp", 900.0), _row("N", "USD", None)]
    result = valuation(rated, rows, [], "EUR", DAY)
    assert result.total == pytest.approx(100.0)
    assert [(x.symbol, x.reason) for x in result.excluded] == [
        ("G", "kein Wechselkurs für GBp"),
        ("N", "kein Kurs"),
    ]
    assert result.weights == [None, None, None]
    nothing = valuation(rated, [_row("G", "GBp", 900.0)], [], "EUR", DAY)
    assert nothing.total is None and nothing.weights == [1.0]
    assert valuation(rated, [], [], "EUR", DAY).total == 0


def test_realized_uses_the_rate_of_the_day_of_sale(rated):
    sales = [
        _sale("USD", 125.0, DAY),
        _sale("USD", 100.0, LATER + timedelta(days=9)),
        _sale("USD", None, DAY),
    ]
    result = valuation(rated, [], sales, "EUR", LATER)
    assert result.realized == pytest.approx(200.0) and result.realized_excluded == []
    early = valuation(rated, [], [_sale("USD", 5.0, DAY - timedelta(days=1))], "EUR", LATER)
    assert early.realized is None and early.realized_excluded[0].symbol == "XUSD"


def test_rates_edge_cases():
    rates = Rates("EUR")
    same = rates.convert(3.0, "EUR", DAY)
    assert same is not None and same.amount == 3.0 and same.rate_day is None
    assert rates.convert(3.0, "", DAY) is None and rates.convert(None, "EUR", DAY) is None
    assert rates.convert(3.0, "USD", DAY) is None


def test_weights_in_one_currency_need_no_rate():
    assert position_weights([30.0, 10.0], ["USD", "USD"], [None, None]) == [0.75, 0.25]
    assert position_weights([30.0, None], ["USD", "USD"], [None, None]) == [None, None]
    assert position_weights([30.0, 10.0], ["", ""], [None, None]) == [None, None]
    assert position_weights([], [], []) == []


def test_rates_are_read_with_one_query(rated):
    seen: list[str] = []
    engine = rated.get_bind()

    def count(_conn, _cursor, statement, *_rest) -> None:
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        load_rates(rated, "EUR", ["USD", "CAD", "AUD", "EUR"])
        load_rates(rated, "EUR", ["EUR"])
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(seen) == 1


def test_portfolio_api_reports_currency_and_what_is_left_out(client, session):
    session.execute(delete(MacroPoint))
    session.commit()
    why = {"intent": "Option auf Cobre Alto", "exit_condition": "Verkauf bei Verwässerung"}
    body = {"symbol": "DJEX", "quantity": 10, "avg_price": 1.0, **why}
    assert client.post("/api/v1/portfolio/holdings", json=body).status_code == 200
    data = client.get("/api/v1/portfolio").json()
    assert data["base_currency"] == "EUR" and data["total_value"] is None
    assert data["excluded"] == [{"symbol": "DJEX", "reason": "kein Wechselkurs für USD"}]
    session.add(MacroPoint(series="DEXUSEU", day=DAY, value=1.25))
    session.commit()
    data = client.get("/api/v1/portfolio").json()
    held = data["holdings"][0]
    assert data["total_value"] == pytest.approx(held["market_value"] / 1.25)
    assert data["rates_as_of"] == DAY.isoformat() and data["excluded"] == []
    assert session.scalar(select(Stock.currency).where(Stock.symbol == "DJEX")) == "USD"


def test_base_currency_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("WATCHSTREET_BASE_CURRENCY", " cad ")
    assert load_settings().base_currency == "CAD"
