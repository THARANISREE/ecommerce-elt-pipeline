"""Upload one day's partition of CSV files to S3 (the 'land' step).

Usage:
    python -m elt.upload_to_s3 --ds 2026-11-30 [--dry-run]
"""
import argparse
import os
from pathlib import Path

from elt.config import ENTITIES, s3_key


def upload_partition(ds: str, local_dir: str, bucket: str, prefix: str, dry_run: bool = False) -> list[str]:
    keys = []
    client = None
    if not dry_run:
        import boto3
        client = boto3.client("s3")
    for entity in ENTITIES:
        path = Path(local_dir) / entity / f"dt={ds}" / f"{entity}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing extract file: {path}")
        key = s3_key(prefix, entity, ds)
        print(f"{'[dry-run] ' if dry_run else ''}{path} -> s3://{bucket}/{key}")
        if client:
            client.upload_file(str(path), bucket, key)  # overwrite is idempotent
        keys.append(key)
    return keys


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    upload_partition(a.ds, os.environ.get("LOCAL_DATA_DIR", "data"),
                     os.environ.get("S3_BUCKET", "your-bucket"), os.environ.get("S3_PREFIX", "ecommerce"),
                     a.dry_run)
