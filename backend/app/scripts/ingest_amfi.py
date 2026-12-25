"""Manual AMFI ingestion with a non-writing production preflight mode."""
from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import text

from app.db import SessionLocal
from app.providers.archive_factory import create_production_archive_store
from app.services.amfi_ingestion import ingest_latest_amfi_feed


SUCCESS_STATUSES = {"completed", "completed_with_warnings"}


def is_successful_ingestion_status(status: str) -> bool:
    """Warnings indicate a completed ingestion requiring reconciliation, not a failed run."""
    return status in SUCCESS_STATUSES


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fund-type",
        choices=("mutual_fund", "sif", "both"),
        help="Official AMFI feed to ingest (not used with --check-only).",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Verify production database and private archive bucket access without fetching or writing NAV data.",
    )
    args = parser.parse_args()

    if not args.check_only and not args.fund_type:
        parser.error("--fund-type is required unless --check-only is used")

    store = create_production_archive_store()
    try:
        if args.check_only:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
            store.check_bucket()
            print(json.dumps({
                "status": "ready",
                "database": "reachable",
                "storage": "reachable",
                "ingestion_performed": False,
            }, sort_keys=True))
            return 0

        fund_types = (
            ("mutual_fund", "sif") if args.fund_type == "both" else (args.fund_type,)
        )
        with SessionLocal() as db:
            for fund_type in fund_types:
                result = ingest_latest_amfi_feed(db, store, fund_type=fund_type)
                print(json.dumps({
                    "provider_code": result.provider_code,
                    "status": result.status,
                    "records_seen": result.records_seen,
                    "records_written": result.records_written,
                    "schemes_created": result.schemes_created,
                    "conflicts": result.conflicts,
                    "archive_key": result.archive_key,
                }, sort_keys=True))
                if not is_successful_ingestion_status(result.status):
                    return 2
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
