# Sales CSV to SQLite Pipeline

A small Python ETL practice project. An order CSV goes in; clean rows go into
SQLite; SQL prints daily revenue and the top five products by revenue.

## Live demo

[Try the browser demo](https://sathvikbhaskar.github.io/sales-csv-sqlite/).
Import the sample twice to compare inserted and skipped rows. The demo uses
the same Python pipeline via Pyodide and an in-tab SQLite database. Optional
CSV input is processed locally, not uploaded. The database clears on refresh.

The static demo is in docs/. After editing the pipeline or the sample, copy
sales_pipeline.py and sample_sales.csv into docs/ to keep the demo in sync.

## Run on Windows

Extract the ZIP and open PowerShell in the extracted Sales-CSV-SQLite folder.
The commands need Python 3.10 or later, with no packages, cloud, or server.

    py -3 sales_pipeline.py sample_sales.csv
    py -3 sales_pipeline.py sample_sales.csv
    py -3 -m unittest -v

If your Python command is python or python3 instead of py -3, use it in place
of py -3. To choose a different database, add --db another.db.

The first import into a new sales.db inserts 4 orders, skips 1 duplicate, and
rejects 2 rows. The rerun inserts 0 orders, skips 5 duplicates, and rejects the
same 2 rows. Both runs report daily revenues of 25.45 and 42.00. Notebook ranks
first with 31.95 in revenue. The sample uses fictional orders in a single
currency. Delete the generated database only if you want to reset the demo.

## Walk through the code

1. Extract: csv.DictReader maps each row to the CSV headers.
2. Transform: parse_order checks required values, a real calendar date and a
   positive amount. Invalid rows are reported with their CSV line numbers.
   Money is stored as integer cents so sums don't accumulate floating-point
   rounding errors.
3. Load: SQLite uses order_id as the primary key. An insert with an existing
   order ID is skipped, including on later runs. A transaction commits the
   batch or rolls it back on a file-level error.
4. Report: GROUP BY and SUM aggregate by date and product. The product report
   sorts by revenue and uses product name to break ties consistently.

## Interview practice

Explain why Python cleans the raw input while SQL aggregates the stored rows.
Then add one sale, one invalid date and one repeated order ID, and predict what
will change before you rerun. For a SQL exercise, write a query returning the
three highest-revenue days without copying the existing query.

The project deliberately keeps the first valid copy of each order ID.
It does not implement corrections, refunds, multiple currencies or scheduled
jobs. A real pipeline would need an explicit policy for updated orders.
