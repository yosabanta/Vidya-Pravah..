"""Safe cleanup script for VidyaPravah development seed data (`vidyapravah_dev` ONLY).

Safety guarantees:
1. Refuses to run against `vidyapravah` (production) or any database other than `vidyapravah_dev`.
2. Refuses to run unless APP_ENV is positively identified as development/test/local.
3. Requires explicit `--confirm` (or `--dry-run`) before modifying data.
4. Deletes only seeded development records inside `vidyapravah_dev` and never drops production databases.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.mongo import mongo_manager  # noqa: E402

PROTECTED_PRODUCTION_DB = "vidyapravah"
TARGET_DEV_DB = "vidyapravah_dev"
ALLOWED_DEV_ENVS = {"development", "dev", "test", "testing", "local"}

SEEDED_COLLECTIONS = [
    "users",
    "skills",
    "courses",
    "placement_roles",
    "gate_passes",
    "qr_tokens",
    "guard_logs",
    "attendance_sessions",
    "attendance_tokens",
    "attendance_records",
    "complaints",
    "notices",
    "materials",
    "help_requests",
    "notifications",
    "activity_logs",
]


def _redact_uri_host(uri: str) -> str:
    if not uri:
        return "<missing>"
    parsed = urlsplit(uri)
    host_part = parsed.hostname or "<unknown-host>"
    return f"{parsed.scheme}://<redacted>@{host_part}"


def validate_safety(target_db: str) -> str:
    settings = get_settings()
    env_val = settings.app_env.strip().lower()
    if env_val not in ALLOWED_DEV_ENVS:
        print(
            f"[SAFETY REFUSAL] APP_ENV='{settings.app_env}' is not a development/test environment.",
            file=sys.stderr,
        )
        sys.exit(2)

    if not settings.mongodb_uri.strip():
        print("[SAFETY REFUSAL] MONGODB_URI is not configured.", file=sys.stderr)
        sys.exit(2)

    requested_db = target_db.strip()
    print(f"[SAFETY] Environment mode: {settings.app_env}")
    print(f"[SAFETY] Cluster target: {_redact_uri_host(settings.mongodb_uri)}")
    print(f"[SAFETY] Configured .env DB: {settings.mongodb_db_name.strip()} (protected)")
    print(f"[SAFETY] Cleanup target DB: {requested_db}")

    if requested_db.lower() == PROTECTED_PRODUCTION_DB:
        print(
            "[SAFETY REFUSAL] Refusing to clear or modify production database 'vidyapravah'.",
            file=sys.stderr,
        )
        sys.exit(2)

    if requested_db != TARGET_DEV_DB:
        print(
            f"[SAFETY REFUSAL] Cleanup only permits target database '{TARGET_DEV_DB}', got '{requested_db}'.",
            file=sys.stderr,
        )
        sys.exit(2)

    return TARGET_DEV_DB


def run_clear(*, dry_run: bool, confirm: bool, target_db: str) -> int:
    if not dry_run and not confirm:
        print(
            "Refusing to delete without an explicit mode flag. Pass '--dry-run' or '--confirm'.",
            file=sys.stderr,
        )
        return 1

    safe_db_name = validate_safety(target_db)
    db = mongo_manager.connect(db_name_override=safe_db_name)
    assert db.name == TARGET_DEV_DB and db.name != PROTECTED_PRODUCTION_DB

    seed_filter = {
        "$or": [
            {"dev_seeded": True},
            {"id": {"$regex": r"^dev_"}},
        ]
    }
    mode_label = "DRY-RUN (NO DELETES)" if dry_run else "LIVE CLEANUP (--confirm)"
    print(f"\n=== VidyaPravah Development Seed Cleanup [{mode_label}] -> DB: {db.name} ===")

    total_deleted = 0
    try:
        for col_name in SEEDED_COLLECTIONS:
            col = db[col_name]
            matched = col.count_documents(seed_filter)
            if dry_run:
                print(f"  {col_name:<22} | would_delete={matched}")
                total_deleted += matched
            else:
                res = col.delete_many(seed_filter)
                deleted = int(res.deleted_count)
                print(f"  {col_name:<22} | deleted={deleted}")
                total_deleted += deleted

        print(
            f"\nSummary ({mode_label}): "
            f"{'would_delete' if dry_run else 'deleted'}={total_deleted} seeded record(s) from {db.name}."
        )
        return 0
    finally:
        mongo_manager.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safe cleanup script for VidyaPravah seeded development data (vidyapravah_dev only)."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview how many seeded development documents would be removed.",
    )
    mode_group.add_argument(
        "--confirm",
        action="store_true",
        help="Explicitly confirm deletion of seeded development records in vidyapravah_dev.",
    )
    parser.add_argument(
        "--db",
        default=TARGET_DEV_DB,
        help=f"Target database name (only '{TARGET_DEV_DB}' is permitted).",
    )
    args = parser.parse_args()
    return run_clear(dry_run=args.dry_run, confirm=args.confirm, target_db=args.db)


if __name__ == "__main__":
    raise SystemExit(main())
