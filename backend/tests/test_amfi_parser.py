from decimal import Decimal
from app.providers.amfi import parse_amfi_nav


def test_parses_current_eight_column_record_and_section_context():
    content = """Axis Mutual Fund
Open Ended Schemes(Equity Scheme - Large Cap Fund)
120586;INF109K01480;-;Example Large Cap Fund;Direct Plan;Growth Option;123.4567;21-May-2026
"""
    rows = parse_amfi_nav(content)
    assert len(rows) == 1
    row = rows[0]
    assert row.scheme_code == "120586"
    assert row.fund_house == "Axis Mutual Fund"
    assert row.scheme_type == "Open Ended Schemes"
    assert row.category == "Equity Scheme - Large Cap Fund"
    assert row.plan == "Direct Plan"
    assert row.option == "Growth Option"
    assert row.nav == Decimal("123.4567")
    assert row.raw_nav_value == "123.4567"
    assert row.nav_date.isoformat() == "2026-05-21"
    assert row.raw_line.startswith("120586;")


def test_keeps_legacy_six_column_compatibility():
    rows = parse_amfi_nav("AMC\n100;-;-;Legacy Growth Fund;12.3400;21-May-2026\n")
    assert len(rows) == 1
    assert rows[0].plan is None
    assert rows[0].option is None
    assert rows[0].nav == Decimal("12.3400")
    assert rows[0].raw_nav_value == "12.3400"


def test_rejects_zero_non_finite_and_malformed_rows():
    content = """AMC
100;-;-;Zero Fund;Direct Plan;Growth;0.0000;21-May-2026
101;-;-;Invalid Fund;Direct Plan;Growth;NaN;21-May-2026
102;-;-;Bad Date;Direct Plan;Growth;10.0000;not-a-date
not-a-row
"""
    assert parse_amfi_nav(content) == []


def test_parses_sif_identifier_only_in_sif_mode():
    content = """Open Ended Schemes(Equity Oriented Investment Strategies - Equity Long-Short Fund)
Altiva SIF
SIF-120;INF754K30094;-;Altiva Equity Ex-Top 100 Long-Short Fund;Direct Plan;Growth;10.9975;18-Dec-2026
"""
    assert parse_amfi_nav(content) == []
    rows = parse_amfi_nav(content, fund_type="sif")
    assert len(rows) == 1
    assert rows[0].scheme_code == "SIF-120"
    assert rows[0].fund_type == "sif"
    assert rows[0].fund_house == "Altiva SIF"
    assert rows[0].nav == Decimal("10.9975")
