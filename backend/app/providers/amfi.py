"""Parser/client for AMFI's official daily mutual-fund NAV text download."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import re

from dateutil import parser as date_parser
import httpx


@dataclass
class AmfiNavRow:
    scheme_code: str
    isin_growth_or_payout: str | None
    isin_reinvestment: str | None
    scheme_name: str
    nav: Decimal
    nav_date: date
    fund_house: str | None
    scheme_type: str | None
    category: str | None
    raw_line: str


def parse_amfi_nav(text: str) -> list[AmfiNavRow]:
    """Parse AMFI NAVAll.txt while preserving its source section context."""
    rows: list[AmfiNavRow] = []
    fund_house: str | None = None
    scheme_type: str | None = None
    category: str | None = None

    for raw in text.replace("\ufeff", "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(";")]

        if len(parts) == 1:
            heading = re.match(
                r"^((?:Open|Close)\s+Ended|Interval)\s+Schemes?\s*(?:\((.*)\))?\s*$",
                line,
                flags=re.IGNORECASE,
            )
            if heading:
                scheme_type = re.sub(r"\s+", " ", heading.group(1)).title() + " Schemes"
                category = (heading.group(2) or "").strip() or None
            elif line.lower().startswith(("scheme code", "net asset value")):
                continue
            else:
                fund_house = line
                scheme_type = None
                category = None
            continue

        if len(parts) < 6 or not parts[0].isdigit():
            continue

        code, isin1, isin2, name, nav_text, date_text = parts[:6]
        try:
            nav = Decimal(nav_text.replace(",", ""))
            nav_date = date_parser.parse(date_text, dayfirst=True).date()
        except (InvalidOperation, ValueError, TypeError, OverflowError):
            continue

        if not nav.is_finite() or nav <= 0 or not name:
            continue

        rows.append(
            AmfiNavRow(
                scheme_code=code,
                isin_growth_or_payout=isin1 if isin1 and isin1 != "-" else None,
                isin_reinvestment=isin2 if isin2 and isin2 != "-" else None,
                scheme_name=name,
                nav=nav,
                nav_date=nav_date,
                fund_house=fund_house,
                scheme_type=scheme_type,
                category=category,
                raw_line=raw,
            )
        )
    return rows


async def fetch_amfi_nav(url: str, timeout: float, user_agent: str) -> tuple[str, str]:
    headers = {"User-Agent": user_agent, "Accept": "text/plain,*/*"}
    async with httpx.AsyncClient(
        timeout=timeout, follow_redirects=True, headers=headers
    ) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text, str(response.url)
