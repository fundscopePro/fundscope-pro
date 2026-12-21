import httpx
import pytest

from app.providers.amfi_client import AmfiFeedError, fetch_latest_nav_rows, fetch_latest_nav_text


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
