from decimal import Decimal
from app.providers.amfi import parse_amfi_nav


def test_parses_valid_amfi_record_and_section_context():
    content = """Axis Mutual Fund
Open Ended Schemes(Equity Scheme - Large Cap Fund)
120586;INF109K01480;-;Example Large Cap Fund - Direct Plan - Growth;123.4567;21-May-2026
"""
    rows = parse_amfi_nav(content)
    assert len(rows) == 1
    row = rows[0]
    assert row.scheme_code == "120586"
    assert row.fund_house == "Axis Mutual Fund"
    assert row.scheme_type == "Open Ended Schemes"
    assert row.category == "Equity Scheme - Large Cap Fund"
    assert row.nav == Decimal("123.4567")
    assert row.nav_date.isoformat() == "2026-05-21"
    assert row.raw_line.startswith("120586;")


def test_rejects_zero_non_finite_and_malformed_rows():
    content = """AMC
100;-;-;Zero Fund;0.0000;21-May-2026
101;-;-;Invalid Fund;NaN;21-May-2026
102;-;-;Bad Date;10.0000;not-a-date
not-a-row
"""
    assert parse_amfi_nav(content) == []
