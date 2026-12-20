from app.providers.amfi import parse_amfi_nav

def test_parses_valid_amfi_record_and_context():
    sample = """Axis Mutual Fund\nOpen Ended Schemes(Equity Scheme - Large Cap Fund)\n120586;INF109K01480;-;Example Large Cap Fund - Direct Plan - Growth;123.4567;21-May-2026\n"""
    rows = parse_amfi_nav(sample)
    assert len(rows) == 1
    assert rows[0].scheme_code == "120586"
    assert rows[0].fund_house == "Axis Mutual Fund"
    assert str(rows[0].nav) == "123.4567"
    assert rows[0].nav_date.isoformat() == "2026-05-21"

def test_skips_zero_nav_and_malformed_rows():
    sample = "AMC\n100;-;-;Zero Fund;0.0000;21-May-2026\nnot-a-row\n"
    assert parse_amfi_nav(sample) == []
