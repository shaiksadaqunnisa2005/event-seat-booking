"""Verify that a database built from the MIGRATIONS has every guarantee the app relies on.

Usage (from the project folder, venv active):
    python scripts/check_schema.py                 # uses DATABASE_URL from .env
    python scripts/check_schema.py "postgresql://user:pass@host/dbname"

Prints PASS/FAIL per item and exits with code 1 if anything is missing.
Tests build tables from the models; production builds them from migrations.
This script proves the two agree on the things that protect inventory.
"""
import os
import sys

NAMED_CONSTRAINTS = [
    # (table, constraint name, text its definition must contain)
    ("events", "ck_events_capacity_positive", "capacity > 0"),
    ("holds", "ck_holds_quantity_positive", "quantity > 0"),
    ("holds", "ck_holds_expiry_after_creation", "expires_at > created_at"),
    ("holds", "ck_holds_status_valid", "ACTIVE"),
    ("bookings", "ck_bookings_quantity_positive", "quantity > 0"),
    ("bookings", "ck_bookings_status_valid", "CONFIRMED"),
    ("idempotency_records", "uq_idempotency_user_key", "UNIQUE (user_id, idempotency_key)"),
]
UNNAMED_UNIQUES = [
    # (table, definition text)  - names are auto-generated, so match on the columns
    ("bookings", "UNIQUE (hold_id)"),
    ("bookings", "UNIQUE (booking_ref)"),
]
INDEXES = [
    # (index name, text its definition must contain)
    ("uq_users_email_lower", "UNIQUE"),
    ("uq_users_email_lower", "lower("),
    ("ix_holds_event_status_expires", "event_id, status, expires_at"),
    ("ix_bookings_event_status", "event_id, status"),
]


def evaluate(constraints, indexes):
    """constraints: [(table, name, definition)], indexes: [(name, definition)] -> list of (ok, label)."""
    results = []
    by_name = {(t, n): d for t, n, d in constraints}
    for table, name, needle in NAMED_CONSTRAINTS:
        d = by_name.get((table, name))
        results.append((d is not None and needle in d, f"{table}.{name}  ({needle})"))
    for table, needle in UNNAMED_UNIQUES:
        ok = any(t == table and needle in d for t, _, d in constraints)
        results.append((ok, f"{table}  {needle}"))
    idx = dict(indexes)
    for name, needle in INDEXES:
        d = idx.get(name)
        results.append((d is not None and needle in d, f"index {name}  ({needle})"))
    return results


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else None
    if not url:
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        url = os.environ.get("DATABASE_URL", "")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if not url:
        sys.exit("No database URL. Pass one as an argument or set DATABASE_URL in .env")

    import psycopg2

    with psycopg2.connect(url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) "
            "FROM pg_constraint WHERE connamespace = 'public'::regnamespace"
        )
        constraints = cur.fetchall()
        cur.execute("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'")
        indexes = cur.fetchall()

    results = evaluate(constraints, indexes)
    for ok, label in results:
        print(("PASS  " if ok else "FAIL  ") + label)
    failed = [label for ok, label in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("Missing from this database. Paste this whole output to your assistant.")
        sys.exit(1)


if __name__ == "__main__":
    main()
