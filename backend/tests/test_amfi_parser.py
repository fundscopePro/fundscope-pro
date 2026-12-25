from decimal import Decimal
import pytest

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


@pytest.mark.parametrize("row, message", [
    ("100;-;-;Zero Fund;Direct Plan;Growth;0.0000;21-May-2026", "positive finite"),
    ("101;-;-;Invalid Fund;Direct Plan;Growth;NaN;21-May-2026", "positive finite"),
    ("102;-;-;Bad Date;Direct Plan;Growth;10.0000;not-a-date", "NAV date"),
    ("103;-;-;Short Row;Direct Plan;Growth;10.0000", "expected 6 or 8 columns"),
    ("104;-;-;;Direct Plan;Growth;10.0000;21-May-2026", "scheme name is missing"),
])
def test_rejects_malformed_recognized_scheme_rows(row, message):
    with pytest.raises(ValueError, match=message):
        parse_amfi_nav("AMC\n" + row + "\n")


def test_does_not_accept_partial_feed_when_a_recognized_row_is_malformed():
    content = """AMC
100;-;-;Valid Fund;Direct Plan;Growth;10.0000;21-May-2026
101;-;-;Invalid Fund;Direct Plan;Growth;NaN;21-May-2026
"""
    with pytest.raises(ValueError, match="positive finite"):
        parse_amfi_nav(content)


def test_ignores_non_scheme_lines():
    assert parse_amfi_nav("Scheme Code;NAV\nnot-a-row\n") == []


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

@pytest.mark.parametrize("fund_type, malformed_code", [
    ("mutual_fund", "10000X"),
    ("sif", "SIF-12O"),
])
def test_rejects_row_shaped_records_with_malformed_scheme_codes(fund_type, malformed_code):
    valid_code = "SIF-120" if fund_type == "sif" else "120586"
    content = (
        "Scheme Code;ISIN 1;ISIN 2;Scheme Name;Plan;Option;NAV;Date\\n"
        f"{valid_code};INF109K01480;-;Valid Fund;Direct Plan;Growth;123.4567;21-May-2026\\n"
        f"{malformed_code};INF109K01480;-;Malformed Code Fund;Direct Plan;Growth;123.4567;21-May-2026\\n"
    )
    with pytest.raises(ValueError, match="Malformed AMFI scheme code"):
        parse_amfi_nav(content, fund_type=fund_type)

