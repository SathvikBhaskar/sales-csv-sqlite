"""Import a CSV of orders and report sales using only the standard library."""
import argparse
import csv
from datetime import date
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing

FIELDS = {"order_id", "date", "product", "amount"}
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS sales (
    order_id TEXT NOT NULL PRIMARY KEY,
    sale_date TEXT NOT NULL,
    product TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
)
"""
INSERT = """
INSERT INTO sales (order_id, sale_date, product, amount_cents)
VALUES (?, ?, ?, ?)
ON CONFLICT(order_id) DO NOTHING
"""
DAILY_REVENUE = """
SELECT sale_date, SUM(amount_cents) AS revenue
FROM sales
GROUP BY sale_date
ORDER BY sale_date
"""
TOP_PRODUCTS = """
SELECT product, SUM(amount_cents) AS revenue
FROM sales
GROUP BY product
ORDER BY revenue DESC, product ASC
LIMIT 5
"""


def parse_order(row):
    """Validate one CSV row and return values in INSERT order."""
    if None in row or any(row[key] is None for key in FIELDS):
        raise ValueError("wrong number of columns")
    order_id, day, product, amount = (
        row[key].strip() for key in ("order_id", "date", "product", "amount")
    )
    if not order_id or not product:
        raise ValueError("order ID and product are required")
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
            raise ValueError
        date.fromisoformat(day)
    except ValueError:
        raise ValueError("date must be a valid YYYY-MM-DD") from None
    if not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,2})?", amount):
        raise ValueError("amount needs 1-9 whole digits and at most 2 decimals")
    whole, _, fraction = amount.partition(".")
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if cents == 0:
        raise ValueError("amount must be positive")
    return order_id, day, product, cents


def import_sales(csv_path, db_path):
    """Stream orders into one transaction; keep the first valid row per ID."""
    if csv_path.resolve() == db_path.resolve():
        raise ValueError("the CSV and database must be different files")
    inserted = duplicates = rejected = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(FIELDS) or set(headers) != FIELDS:
            raise ValueError("expected columns: order_id,date,product,amount")
        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.execute(CREATE_TABLE)
            for row in reader:
                try:
                    order = parse_order(row)
                except ValueError as error:
                    rejected += 1
                    print(f"Rejected CSV line {reader.line_num}: {error}", file=sys.stderr)
                    continue
                if conn.execute(INSERT, order).rowcount == 1:
                    inserted += 1
                else:
                    duplicates += 1
            daily = conn.execute(DAILY_REVENUE).fetchall()
            products = conn.execute(TOP_PRODUCTS).fetchall()
    return (inserted, duplicates, rejected), daily, products


def print_report(title, rows):
    print(f"\n{title}")
    if not rows:
        print("  (no sales)")
    for label, cents in rows:
        whole, fraction = divmod(cents, 100)
        print(f"  {label}: {whole}.{fraction:02d}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="CSV file of individual orders")
    parser.add_argument("--db", type=Path, default=Path("sales.db"))
    args = parser.parse_args()
    try:
        counts, daily, products = import_sales(args.csv_file, args.db)
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        parser.exit(1, f"Import failed: {error}\n")
    inserted, duplicates, rejected = counts
    print(f"Inserted: {inserted} | Duplicate IDs: {duplicates} | Rejected: {rejected}")
    print_report("Daily revenue", daily)
    print_report("Top products by revenue", products)


if __name__ == "__main__":
    main()
