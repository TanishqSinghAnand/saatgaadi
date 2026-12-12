"""Create the database schema (Alembic) and seed the SYNTHETIC Chandigarh flood demo.

Usage (from the repo root, with the API virtualenv active or via services/api/.venv):
    python scripts/seed_demo.py            # migrate + seed if the database is empty
    python scripts/seed_demo.py --reset    # migrate + wipe demo data + reseed

DATABASE_URL selects the database (defaults to services/api settings).
Demo accounts (development only - never use in production):
    command@demo.local / responder@demo.local / citizen@demo.local  password: DemoPass!2026
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "services" / "api"
sys.path.insert(0, str(API_DIR))
os.chdir(API_DIR)

from app.core.logging import configure_logging  # noqa: E402
from app.db.base import SessionLocal  # noqa: E402
from app.main import run_migrations  # noqa: E402
from app.services import seed  # noqa: E402
from app.services.uow import commit  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="wipe demo data and reseed")
    args = ap.parse_args()
    configure_logging("WARNING")
    run_migrations()
    db = SessionLocal()
    try:
        if args.reset:
            summary = seed.reset_demo(db, None)
        elif seed.ensure_seeded(db):
            summary = {"seeded": True}
        else:
            summary = {"seeded": False, "note": "database already has users - use --reset to reseed"}
        commit(db)
    finally:
        db.close()
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
