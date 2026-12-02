"""Generate one day of synthetic e-commerce source data (the 'extract' step).

Deterministic per date, so re-running a date (retry / backfill) produces
identical files. Intentionally includes ~2% duplicate order rows so the
dedup logic and dbt tests have something real to catch.

Usage:
    python -m elt.generate_data --ds 2026-11-30 --out data
"""
import argparse
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from elt.config import ENTITIES

FIRST = ["Aarav", "Diya", "Arjun", "Ananya", "Vihaan", "Meera", "Rohan", "Isha", "Karthik", "Priya",
         "Sneha", "Rahul", "Divya", "Aditya", "Kavya", "Nikhil", "Lakshmi", "Suresh", "Pooja", "Varun"]
LAST = ["Sharma", "Iyer", "Reddy", "Nair", "Gupta", "Patel", "Kumar", "Singh", "Menon", "Das", "Rao", "Shah"]
CITIES = [("Bengaluru", "Karnataka"), ("Chennai", "Tamil Nadu"), ("Mumbai", "Maharashtra"),
          ("Hyderabad", "Telangana"), ("Delhi", "Delhi"), ("Pune", "Maharashtra"),
          ("Kolkata", "West Bengal"), ("Kochi", "Kerala"), ("Ahmedabad", "Gujarat")]
CATEGORIES = {
    "Electronics": ["Earbuds", "Power Bank", "Smart Watch", "Bluetooth Speaker", "Webcam"],
    "Home & Kitchen": ["Mixer Grinder", "Air Fryer", "Water Bottle", "Cookware Set", "Vacuum Flask"],
    "Fashion": ["Running Shoes", "Backpack", "Sunglasses", "Jacket", "Wallet"],
    "Books": ["Data Engineering Handbook", "SQL Cookbook", "Python Crash Course", "Clean Code", "Atomic Habits"],
    "Fitness": ["Yoga Mat", "Dumbbell Set", "Resistance Bands", "Skipping Rope", "Protein Shaker"],
}
STATUSES = ["placed", "shipped", "delivered", "delivered", "delivered", "cancelled", "returned"]
PAYMENTS = ["upi", "credit_card", "debit_card", "cod", "net_banking"]

CUSTOMER_POOL = 600
EPOCH = date(2023, 1, 1)
LAST_SIGNUP = date(2026, 12, 31)


def build_customers() -> list[dict]:
    rng = random.Random(42)
    span = (LAST_SIGNUP - EPOCH).days
    rows = []
    for i in range(1, CUSTOMER_POOL + 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        city, state = rng.choice(CITIES)
        rows.append({
            "customer_id": f"C{i:05d}",
            "first_name": first,
            "last_name": last,
            "email": f"{first}.{last}{i}@example.com".lower(),
            "city": city,
            "state": state,
            "signup_date": (EPOCH + timedelta(days=rng.randint(0, span))).isoformat(),
        })
    return rows


def build_products() -> list[dict]:
    rng = random.Random(7)
    rows, n = [], 1
    for category, names in CATEGORIES.items():
        for name in names:
            for variant in ("Lite", "Standard", "Pro"):
                rows.append({
                    "product_id": f"P{n:04d}",
                    "product_name": f"{name} {variant}",
                    "category": category,
                    "unit_price": round(rng.uniform(149, 9999), 2),
                })
                n += 1
    return rows


def build_orders(ds: date, customers: list[dict], products: list[dict]):
    rng = random.Random(int(ds.strftime("%Y%m%d")))
    eligible = [c for c in customers if c["signup_date"] <= ds.isoformat()]
    if not eligible:
        return [], []
    orders, items = [], []
    for n in range(1, rng.randint(150, 250) + 1):
        order_id = f"O{ds:%Y%m%d}{n:04d}"
        ts = datetime(ds.year, ds.month, ds.day) + timedelta(seconds=rng.randint(0, 86399))
        orders.append({
            "order_id": order_id,
            "customer_id": rng.choice(eligible)["customer_id"],
            "order_ts": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "status": rng.choice(STATUSES),
            "payment_method": rng.choice(PAYMENTS),
        })
        for k in range(1, rng.randint(1, 4) + 1):
            p = rng.choice(products)
            items.append({
                "order_item_id": f"{order_id}-{k}",
                "order_id": order_id,
                "product_id": p["product_id"],
                "quantity": rng.randint(1, 5),
                "unit_price": p["unit_price"],
                "discount_pct": rng.choice([0, 0, 0, 5, 10, 15, 20]),
            })
    # inject duplicate order rows (simulates at-least-once delivery from the source)
    dupes = rng.sample(orders, k=max(1, len(orders) // 50))
    orders.extend(dict(d) for d in dupes)
    rng.shuffle(orders)
    return orders, items


def _write(path: Path, entity: str, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ENTITIES[entity])
        w.writeheader()
        w.writerows(rows)
    return path


def generate(ds: str, out_dir: str = "data") -> dict[str, Path]:
    """Write all four entity files for `ds`; return {entity: path}."""
    d = date.fromisoformat(ds)
    customers = build_customers()
    products = build_products()
    orders, items = build_orders(d, customers, products)
    snapshot = [c for c in customers if c["signup_date"] <= ds]  # daily full snapshot
    data = {"customers": snapshot, "products": products, "orders": orders, "order_items": items}
    root = Path(out_dir)
    return {e: _write(root / e / f"dt={ds}" / f"{e}.csv", e, rows) for e, rows in data.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True, help="logical date YYYY-MM-DD")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    for entity, p in generate(args.ds, args.out).items():
        print(f"wrote {p}")
