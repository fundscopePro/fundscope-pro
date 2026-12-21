"""HTTP client for AMFI's official latest mutual-fund NAV publication."""
from __future__ import annotations

import httpx

from app.providers.amfi import parse_amfi_nav, AmfiNavRow

AMFI_NAV_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
MAX_FEED_BYTES = 20 * 1024 * 1024


class AmfiFeedError(RuntimeError):
    """Raised when AMFI's response cannot safely be treated as a NAV feed."""


def fetch_latest_nav_text(client: httpx.Client | None = None) -> str:
    """Fetch the official AMFI text feed; never substitutes third-party data."""
    owns_client = client is None
    session = client or httpx.Client(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": "FundscopePro/1.0 (official AMFI NAV ingestion)"},
    )
    try:
        response = session.get(AMFI_NAV_URL)
        response.raise_for_status()
        if len(response.content) > MAX_FEED_BYTES:
            raise AmfiFeedError("AMFI response exceeded the configured size limit")
        try:
            text = response.content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AmfiFeedError("AMFI response was not valid UTF-8 text") from exc
        if "Scheme Code" not in text[:1000] or ";" not in text[:1000]:
            raise AmfiFeedError("Response did not match the expected AMFI NAV feed header")
        return text
    except httpx.HTTPError as exc:
        raise AmfiFeedError(f"Could not retrieve the official AMFI NAV feed: {exc}") from exc
    finally:
        if owns_client:
            session.close()


def fetch_latest_nav_rows(client: httpx.Client | None = None) -> list[AmfiNavRow]:
    """Fetch and parse AMFI's latest feed without writing records to a database."""
    return parse_amfi_nav(fetch_latest_nav_text(client))
