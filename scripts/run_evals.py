"""Run evaluation metrics for a scan and print a JSON summary.

Usage (from apps/api with its venv active):

    python ../../scripts/run_evals.py <scan_id>
    python ../../scripts/run_evals.py --latest
"""

import argparse
import json
import sys
import uuid

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models import ScanJob
from app.services.evals.runner import run_scan_evals


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Release Radar scan evals")
    parser.add_argument("scan_id", nargs="?", help="scan UUID to evaluate")
    parser.add_argument("--latest", action="store_true", help="evaluate the newest scan")
    args = parser.parse_args()

    session = get_session_factory()()
    try:
        if args.latest:
            scan = session.execute(
                select(ScanJob).order_by(ScanJob.created_at.desc()).limit(1)
            ).scalar_one_or_none()
            if scan is None:
                print("No scans found", file=sys.stderr)
                return 1
            scan_id = scan.id
        elif args.scan_id:
            scan_id = uuid.UUID(args.scan_id)
        else:
            parser.print_help()
            return 2

        summary = run_scan_evals(session, scan_id)
        session.commit()
        print(json.dumps(summary, indent=2))
        return 0 if summary["all_passed"] else 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
