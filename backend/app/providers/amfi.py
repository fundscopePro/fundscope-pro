"""Parser/client for AMFI's official daily mutual-fund NAV text download."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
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
    rows: list[AmfiNavRow] = []
    fund_house = scheme_type = category = None
    for raw in text.replace("\ufeff", "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(";")]
        if len(parts) == 1:
            if line.lower().startswith(("open ended", "close ended", "interval")):
                scheme_type = line
                category = None
            elif line.lower().startswith(("scheme code", "net asset value")):
                continue
            else:
                fund_house = line
            continue
        if len(parts) < 6 or not parts[0].isdigit():
            continue
        code, isin1, isin2, name, nav_text, date_text = parts[:6]
        try:
            nav = Decimal(nav_text.replace(",", ""))
            nav_date = date_parser.parse(date_text, dayfirst=True).date()
        except (InvalidOperation, ValueError, TypeError, OverflowError):
            continue
        if nav <= 0 or not name:
            continue
        rows.append(AmfiNavRow(code, isin1 if isin1 and isin1 != "-" else None,
            isin2 if isin2 and isin2 != "-" else None, name, nav, nav_date,
            fund_house, scheme_type, category, raw))
    return rows

async def fetch_amfi_nav(url: str, timeout: float, user_agent: str) -> tuple[str, str]:
    headers = {"User-Agent": user_agent, "Accept": "text/plain,*/*"}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text, str(response.url)
