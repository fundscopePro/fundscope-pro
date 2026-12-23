"""Manually ingest official AMFI NAV feeds after durable archival is configured."""
from __future__ import annotations

import argparse
import json
import sys

from app.db import SessionLocal
from app.providers.archive_factory import create_production_archive_store
from app.services.amfi_ingestion import ingest_latest_amfi_feed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fund-type",
        choices=("mutual_fund", "sif", "both"),
        required=True,
    )
    args = parser.parse_args()

    store = create_production_archive_store()
    try:
        fund_types = (
            ("mutual_fund", "sif") if args.fund_type == "both" else (args.fund_type,)
        )
        with SessionLocal() as db:
            for fund_type in fund_types:
                result = ingest_latest_amfi_feed(
                    db, store, fund_type=fund_type,
                )
                print(json.dumps({
                    "provider_code": result.provider_code,
                    "status": result.status,
                    "records_seen": result.records_seen,
                    "records_written": result.records_written,
                    "schemes_created": result.schemes_created,
                    "conflicts": result.conflicts,
                    "archive_key": result.archive_key,
                }, sort_keys=True))
                if result.status != "completed":
                    return 2
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
