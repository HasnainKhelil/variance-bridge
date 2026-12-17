import tempfile
import unittest
from pathlib import Path
from openpyxl import load_workbook
import variance_bridge as vb


class TestBridge(unittest.TestCase):
    def setUp(self):
        self.rows = vb.analyze("budget.csv", "actual.csv")

    def test_roastery(self):
        self.assertEqual(list(vb.summary(self.rows).values()),
                         [1360000, -6000, 136000, 119000, -27000, -15000, 1567000])
        self.assertEqual(self.rows[4]["Efficiency"], -20000)
        self.assertEqual(self.rows[5]["Efficiency"], 5000)

    def test_demo_matches_csv(self):
        self.assertEqual(self.rows, vb.bridge(*(vb.read_rows(s.splitlines()) for s in vb.DEMO)))

    def test_fractional_mix(self):
        for n in range(50):
            b = vb.read_rows([vb.DEMO[0].splitlines()[0], "sales,A,1,1.005,", "sales,B,2,3,"])
            a = vb.read_rows([vb.DEMO[0].splitlines()[0], f"sales,B,{n},4,", "sales,A,0,0,"])
            for row in vb.bridge(b, a):
                self.assertEqual(row["Actual"] - row["Budget"], sum(row[k] for k in vb.DRIVERS))

    def test_invalid_csv(self):
        lines = vb.DEMO[0].splitlines()
        for extra in (lines[1], "labor,X,1,2,4", "sales,X,NaN,2,", "other,X,1,1,"):
            with self.assertRaises(ValueError):
                vb.read_rows(lines + [extra], strict=True)

    def test_missing(self):
        rows = vb.bridge(vb.read_rows(vb.DEMO[0].splitlines()), {})
        self.assertEqual(vb.summary(rows)["Actual"], 0)

    def test_workbook(self):
        self.rows[0]["Item"] = "=1+1"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.xlsx"
            vb.excel(self.rows, path)
            book = load_workbook(path)
            self.assertEqual(book.active["D8"].value, 15670)
            self.assertEqual(book["Item detail"]["B2"].data_type, "s")
            book.close()

    def test_markdown(self):
        self.assertEqual(vb.markdown(self.rows), Path("bridge.md").read_text(encoding="utf-8"))

