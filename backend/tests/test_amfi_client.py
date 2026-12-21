import httpx
import pytest

from app.providers.amfi_client import AmfiFeedError, fetch_latest_nav_rows, fetch_latest_sif_nav_rows, fetch_latest_nav_text


FEED = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date
Example Asset Management Company
Open Ended Schemes(Equity Scheme - Large Cap Fund)
123456;INF123A01011;-;Example Fund;Direct Plan;Growth Option;10.2500;21-Dec-2026
"""


def test_fetches_and_parses_official_feed_shape_without_network():
    def handler(request):
        assert str(request.url) == "https://portal.amfiindia.com/spages/NAVAll.txt"
        return httpx.Response(200, text=FEED)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    rows = fetch_latest_nav_rows(client)
    assert len(rows) == 1
    assert rows[0].scheme_code == "123456"
    assert rows[0].plan == "Direct Plan"
    assert rows[0].option == "Growth Option"
    assert str(rows[0].nav) == "10.2500"


def test_rejects_non_amfi_response():
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="<html>blocked</html>"))
    )
    with pytest.raises(AmfiFeedError, match="expected AMFI NAV feed header"):
        fetch_latest_nav_text(client)


def test_http_error_is_reported_as_feed_error():
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(503, text="unavailable"))
    )
    with pytest.raises(AmfiFeedError, match="Could not retrieve"):
        fetch_latest_nav_text(client)


def test_fetches_official_sif_feed_and_preserves_sif_code():
    sif_feed = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date
Open Ended Schemes(Equity Oriented Investment Strategies - Equity Ex-Top 100 Long-Short Fund)
Altiva SIF
SIF-120;INF754K30094;-;Altiva Equity Ex-Top 100 Long-Short Fund;Direct Plan;Growth;10.9975;18-Dec-2026
"""
    def handler(request):
        assert str(request.url) == "https://portal.amfiindia.com/spages/SIF_NAVAll.txt"
        return httpx.Response(200, text=sif_feed)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    rows = fetch_latest_sif_nav_rows(client)
    assert len(rows) == 1
    assert rows[0].scheme_code == "SIF-120"
    assert rows[0].fund_type == "sif"
