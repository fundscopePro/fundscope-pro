"""Parser for AMFI's official mutual-fund and SIF NAV text publications."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re


@dataclass(frozen=True)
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
    raw_nav_value: str
    plan: str | None = None
    option: str | None = None
    fund_type: str = "mutual_fund"


def _parse_date(value: str) -> date:
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError("Unsupported AMFI NAV date")


def parse_amfi_nav(content: str, *, fund_type: str = "mutual_fund") -> list[AmfiNavRow]:
    """Parse AMFI's current eight-column or legacy six-column MF/SIF feed.

    Lines that are not scheme records (section headings, headers and separators)
    are ignored. Once a line has a valid MF/SIF scheme-code shape, however, any
    malformed field fails the entire parse. This prevents a partially malformed
    feed from being accepted as a complete dataset.
    """
    if fund_type not in {"mutual_fund", "sif"}:
        raise ValueError("fund_type must be 'mutual_fund' or 'sif'")
    rows: list[AmfiNavRow] = []
    fund_house = scheme_type = category = None
    for line_number, raw in enumerate(content.replace("\ufeff", "").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(";")]
        if len(parts) == 1:
            heading = re.match(
                r"^((?:Open|Close)\s+Ended|Interval)\s+Schemes?\s*(?:\((.*)\))?\s*$",
                line, flags=re.IGNORECASE,
            )
            if heading:
                scheme_type = re.sub(r"\s+", " ", heading.group(1)).title() + " Schemes"
                category = (heading.group(2) or "").strip() or None
            elif line.lower().startswith(("scheme code", "net asset value")):
                continue
            else:
                fund_house, scheme_type, category = line, None, None
            continue

        valid_code = (
            bool(re.fullmatch(r"SIF-\d+", parts[0], flags=re.IGNORECASE))
            if fund_type == "sif" else parts[0].isdigit()
        )
        if not valid_code:
            # AMFI publishes a multi-column header before the scheme rows.
            # Other six/eight-column records are row-shaped data: rejecting an
            # invalid scheme code avoids silently dropping one scheme while
            # accepting the rest of a partially corrupted feed.
            if parts[0].strip().lower() == "scheme code":
                continue
            # The parser is also used to assert that MF and SIF identifiers
            # stay isolated; a well-formed row for the other feed is ignored.
            if fund_type == "mutual_fund" and re.fullmatch(
                r"SIF-\\d+", parts[0], flags=re.IGNORECASE
            ):
                continue
            if fund_type == "sif" and parts[0].isdigit():
                continue
            if len(parts) in (6, 8):
                raise ValueError(
                    f"Malformed AMFI scheme code at line {line_number}: {parts[0]!r}"
                )
            continue

        if len(parts) == 8:
            code, isin1, isin2, name, plan, option, nav_text, date_text = parts
        elif len(parts) == 6:
            code, isin1, isin2, name, nav_text, date_text = parts
            plan = option = None
        else:
            raise ValueError(
                f"Malformed AMFI scheme row at line {line_number}: expected 6 or 8 columns, got {len(parts)}"
            )

        try:
            nav = Decimal(nav_text.replace(",", ""))
        except InvalidOperation as exc:
            raise ValueError(f"Malformed AMFI NAV at line {line_number}") from exc
        try:
            nav_date = _parse_date(date_text)
        except ValueError as exc:
            raise ValueError(f"Malformed AMFI NAV date at line {line_number}") from exc
        if not nav.is_finite() or nav <= 0:
            raise ValueError(f"AMFI NAV must be a positive finite decimal at line {line_number}")
        if not name:
            raise ValueError(f"AMFI scheme name is missing at line {line_number}")

        rows.append(AmfiNavRow(
            scheme_code=code,
            isin_growth_or_payout=isin1 if isin1 and isin1 != "-" else None,
            isin_reinvestment=isin2 if isin2 and isin2 != "-" else None,
            scheme_name=name, nav=nav, nav_date=nav_date,
            fund_house=fund_house, scheme_type=scheme_type,
            category=category, raw_line=raw, raw_nav_value=nav_text, plan=plan or None,
            option=option or None, fund_type=fund_type,
        ))
    return rows
