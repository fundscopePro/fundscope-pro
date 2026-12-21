"""HTTP clients for AMFI's official MF and SIF NAV publications."""
from __future__ import annotations

import httpx

from app.providers.amfi import AmfiNavRow, parse_amfi_nav

AMFI_MF_NAV_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
AMFI_SIF_NAV_URL = "https://portal.amfiindia.com/spages/SIF_NAVAll.txt"
MAX_FEED_BYTES = 20 * 1024 * 1024


class AmfiFeedError(RuntimeError):
    """Raised when an AMFI response cannot safely be treated as a NAV feed."""


def fetch_nav_bytes(url: str, client: httpx.Client | None = None) -> bytes:
    """Fetch exact response bytes from one allow-listed official AMFI endpoint."""
    if url not in {AMFI_MF_NAV_URL, AMFI_SIF_NAV_URL}:
        raise ValueError("Only the configured official AMFI NAV URLs are allowed")
    owns_client = client is None
    session = client or httpx.Client(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": "FundscopePro/1.0 (official AMFI NAV ingestion)"},
    )
    try:
        response = session.get(url)
        response.raise_for_status()
        payload = response.content
        if len(payload) > MAX_FEED_BYTES:
            raise AmfiFeedError("AMFI response exceeded the configured size limit")
        try:
            text = payload.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AmfiFeedError("AMFI response was not valid UTF-8 text") from exc
        if "Scheme Code" not in text[:1000] or ";" not in text[:1000]:
            raise AmfiFeedError("Response did not match the expected AMFI NAV feed header")
        return payload
    except httpx.HTTPError as exc:
        raise AmfiFeedError(f"Could not retrieve the official AMFI NAV feed: {exc}") from exc
    finally:
        if owns_client:
            session.close()


def fetch_nav_text(url: str, client: httpx.Client | None = None) -> str:
    """Fetch and decode an allow-listed official AMFI NAV publication."""
    return fetch_nav_bytes(url, client).decode("utf-8-sig")


def fetch_latest_nav_text(client: httpx.Client | None = None) -> str:
    """Backward-compatible helper for fetching the official mutual-fund NAV text."""
    return fetch_nav_text(AMFI_MF_NAV_URL, client)


def fetch_latest_nav_rows(client: httpx.Client | None = None) -> list[AmfiNavRow]:
    """Fetch and parse the official AMFI mutual-fund NAV publication."""
    return parse_amfi_nav(fetch_latest_nav_text(client), fund_type="mutual_fund")


def fetch_latest_sif_nav_rows(client: httpx.Client | None = None) -> list[AmfiNavRow]:
    """Fetch and parse the official AMFI SIF NAV publication."""
    return parse_amfi_nav(fetch_nav_text(AMFI_SIF_NAV_URL, client), fund_type="sif")
