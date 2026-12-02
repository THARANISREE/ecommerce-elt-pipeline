import csv
from pathlib import Path

from elt.config import ENTITIES
from elt.generate_data import generate
from elt.load_raw import build_copy_sql

DS = "2026-11-30"


def read(path: Path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_files_and_headers(tmp_path):
    files = generate(DS, str(tmp_path))
    assert set(files) == set(ENTITIES)
    for entity, p in files.items():
        assert list(read(p)[0].keys()) == ENTITIES[entity]


def test_deterministic(tmp_path):
    a = generate(DS, str(tmp_path / "a"))
    b = generate(DS, str(tmp_path / "b"))
    for e in ENTITIES:
        assert a[e].read_text() == b[e].read_text()


def test_referential_integrity(tmp_path):
    f = generate(DS, str(tmp_path))
    order_ids = {r["order_id"] for r in read(f["orders"])}
    customer_ids = {r["customer_id"] for r in read(f["customers"])}
    product_ids = {r["product_id"] for r in read(f["products"])}
    assert all(r["order_id"] in order_ids for r in read(f["order_items"]))
    assert all(r["product_id"] in product_ids for r in read(f["order_items"]))
    assert all(r["customer_id"] in customer_ids for r in read(f["orders"]))


def test_duplicates_are_injected(tmp_path):
    orders = read(generate(DS, str(tmp_path))["orders"])
    ids = [r["order_id"] for r in orders]
    assert len(ids) > len(set(ids))


def test_copy_sql_column_count():
    sql = build_copy_sql("orders", DS)
    assert "$5" in sql and "$6" not in sql
    assert f"dt={DS}" in sql and "METADATA$FILENAME" in sql
