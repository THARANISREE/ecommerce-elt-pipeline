"""COPY INTO Snowflake RAW tables from the S3 external stage (the 'load' step).

Snowflake remembers which files were already loaded (64-day load metadata), so
re-running the same date is idempotent: no duplicate rows from retries.

Usage:
    python -m elt.load_raw --ds 2026-11-30 [--dry-run]
"""
import argparse

from elt.config import ENTITIES, FILE_FORMAT, STAGE, raw_table, snowflake_connection


def build_copy_sql(entity: str, ds: str) -> str:
    cols = ENTITIES[entity]
    selects = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    targets = ", ".join(cols + ["_source_file", "_loaded_at"])
    return (
        f"COPY INTO {raw_table(entity)} ({targets})\n"
        f"FROM (SELECT {selects}, METADATA$FILENAME, CURRENT_TIMESTAMP()\n"
        f"      FROM @{STAGE}/{entity}/dt={ds}/)\n"
        f"FILE_FORMAT = (FORMAT_NAME = {FILE_FORMAT})\n"
        f"ON_ERROR = 'ABORT_STATEMENT'"
    )


def load_partition(ds: str, dry_run: bool = False) -> dict[str, int]:
    loaded = {}
    conn = None if dry_run else snowflake_connection()
    try:
        for entity in ENTITIES:
            sql = build_copy_sql(entity, ds)
            if dry_run:
                print(sql, end="\n\n")
                continue
            cur = conn.cursor()
            cur.execute(sql)
            rows = cur.fetchall()
            # COPY returns one row per file: (file, status, rows_parsed, rows_loaded, ...)
            n = sum(int(r[3]) for r in rows if len(r) > 3 and str(r[1]).upper() == "LOADED")
            loaded[entity] = n
            print(f"{entity}: {n} rows loaded ({len(rows)} file result(s))")
    finally:
        if conn:
            conn.close()
    return loaded


def validate_load(ds: str, min_orders: int = 1) -> None:
    """Fail the pipeline early if the day's orders never reached RAW."""
    conn = snowflake_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            f"SELECT COUNT(*) FROM {raw_table('orders')} WHERE _source_file LIKE %s",
            (f"%dt={ds}/%",),
        )
        n = cur.fetchone()[0]
    finally:
        conn.close()
    if n < min_orders:
        raise ValueError(f"Load validation failed for {ds}: {n} orders in RAW (expected >= {min_orders})")
    print(f"Load validation passed for {ds}: {n} order rows in RAW")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    load_partition(a.ds, a.dry_run)
