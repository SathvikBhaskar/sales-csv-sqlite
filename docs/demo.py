"""Small JSON adapter for the browser UI. Uses the CLI's real import function."""
import contextlib
import io
import json
from pathlib import Path

from sales_pipeline import import_sales

source = Path("/tmp/sales-input.csv")
source.write_bytes(bytes(input_bytes))
errors = io.StringIO()
with contextlib.redirect_stderr(errors):
    counts, daily, products = import_sales(source, Path("/tmp/sales-demo.db"))
json.dumps({"counts": counts, "daily": daily, "products": products,
            "rejected": errors.getvalue().splitlines()})
