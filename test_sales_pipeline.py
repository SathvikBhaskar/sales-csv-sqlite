import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "sales_pipeline.py"
SAMPLE = HERE / "sample_sales.csv"


class PipelineTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        self.db = self.temp / "sales.db"

    def run_import(self, path):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(path), "--db", str(self.db)],
            capture_output=True, text=True, check=False,
        )

    def write_csv(self, content):
        path = self.temp / "custom.csv"
        path.write_text(content, encoding="utf-8")
        return path

    def test_import_and_rerun_leave_identical_reports(self):
        first = self.run_import(SAMPLE)
        second = self.run_import(SAMPLE)
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertIn("Inserted: 4 | Duplicate IDs: 1 | Rejected: 2", first.stdout)
        self.assertIn("Inserted: 0 | Duplicate IDs: 5 | Rejected: 2", second.stdout)
        self.assertEqual(first.stdout.split("\n", 1)[1], second.stdout.split("\n", 1)[1])
        self.assertIn("2026-12-01: 25.45", first.stdout)
        self.assertIn("2026-12-02: 42.00", first.stdout)
        self.assertIn("Notebook: 31.95", first.stdout)
        self.assertEqual(first.stderr.count("Rejected CSV line"), 2)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*), SUM(amount_cents) FROM sales"
            ).fetchone(), (4, 6745))

    def test_conflicting_duplicate_keeps_original_amount(self):
        path = self.write_csv("order_id,date,product,amount\nK1,2026-01-01,Pen,3.10\n"
                              "K1,2026-01-01,Pen,12.25\n")
        result = self.run_import(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Inserted: 1 | Duplicate IDs: 1 | Rejected: 0", result.stdout)
        self.assertIn("Pen: 3.10", result.stdout)

    def test_bad_header_does_not_create_database(self):
        result = self.run_import(self.write_csv("code,value\nK1,1\n"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected columns", result.stderr)
        self.assertFalse(self.db.exists())

    def test_structurally_broken_csv_rolls_back_rows_in_current_import(self):
        self.assertEqual(self.run_import(SAMPLE).returncode, 0)
        path = self.write_csv("order_id,date,product,amount\nK1,2026-01-01,Pen,3.10\n"
                              'K2,2026-01-01,"unclosed')
        self.assertEqual(self.run_import(path).returncode, 1)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*), SUM(amount_cents) FROM sales"
            ).fetchone(), (4, 6745))


if __name__ == "__main__":
    unittest.main()
