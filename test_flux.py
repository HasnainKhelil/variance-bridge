import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from openpyxl import load_workbook
import variance_bridge as vb
from variance_flux import NEW, LOST, BASE

HEAD = "category,item,quantity,rate,output,currency,fx_rate,region,department\n"
PLAN = HEAD + """sales,A,10,10,,EUR,1.1,East,Shop
sales,A,5,20,,EUR,1.1,West,Shop
labor,B,4,5,,EUR,1.1,East,Shop
sales,Exit,2,50,,EUR,1.1,West,Online
overhead,Z,0,10,,EUR,1.1,East,Shop
material,D,20,1,20,EUR,1.1,East,Shop
material,E,10,2,19,EUR,1.1,East,Shop
"""
REAL = HEAD + """sales,A,10,12,,EUR,1.2,East,Shop
sales,A,5,20,,EUR,1.2,West,Shop
labor,B,5,6,,EUR,1.2,East,Shop
sales,Entry,1,80,,EUR,1.2,West,Online
overhead,Z,4,10,,EUR,1.2,East,Shop
material,D,20,1,16,EUR,1.2,East,Shop
material,E,10,2,16,EUR,1.2,East,Shop
"""


class CurrencyValidation(unittest.TestCase):
    header = "category,item,quantity,rate,currency,fx_rate,region\n"
    euro = "sales,A,1,100,EUR,,East\n"
    yen = "sales,B,1,100,JPY,,East\n"
    dollar = "sales,C,1,10,USD,1,West\n"

    def test_unrelated_rate_cannot_enable_mixed_unconverted_currencies(self):
        for other in ("", self.dollar):
            budget = self.header + self.euro + self.yen + other
            actual = budget.replace("100,JPY", "200,JPY")
            for filters in ({}, {"region": "East"}):
                for constant in (True, False):
                    with self.subTest(extra=bool(other), filters=filters, constant=constant):
                        with self.assertRaisesRegex(ValueError, "Multiple local currencies"):
                            vb.analyze(budget, actual, demo=True, filters=filters,
                                       constant=constant)

    def test_single_period_rates_are_resolved_before_currency_check(self):
        budget = self.header + self.euro + self.yen + self.dollar
        actual = budget.replace("EUR,,", "EUR,1.1,").replace("100,JPY,,", "200,JPY,0.007,")
        for constant in (True, False):
            for b, a, start, end in ((budget, actual, 12070, 12140),
                                     (actual, budget, 12140, 12070)):
                with self.subTest(constant=constant, start=start):
                    rows = vb.analyze(b, a, demo=True, constant=constant)
                    self.assertEqual(vb.summary(rows)["Budget"], start)
                    self.assertEqual(vb.summary(rows)["Actual"], end)
                    self.assertEqual(sum("single FX rate" in n for n in rows.notes), 2)
                    self.assertEqual(sum(r["FX"] for r in rows), 0)

    def test_only_items_in_current_slice_require_a_common_currency(self):
        data = self.header + self.euro + self.yen.replace("East", "West")
        rows = vb.analyze(data, data, demo=True, filters={"region": "East"})
        self.assertEqual(vb.summary(rows)["Budget"], 10000)
        self.assertEqual(len(rows.notes), 1)
        with self.assertRaisesRegex(ValueError, "Multiple local currencies"):
            rows.recalc(filters={})

    def test_rate_outside_slice_does_not_add_fx_driver(self):
        data = self.header + self.euro + self.dollar
        rows = vb.analyze(data, data, demo=True)
        self.assertIn("FX", rows.drivers)
        east = rows.recalc(filters={"region": "East"})
        self.assertFalse(east.has_fx)
        self.assertNotIn("FX", east.drivers)
        self.assertEqual(dict(east.audit())["FX"], "No rates")

    def test_unmatched_items_still_require_a_common_currency(self):
        budget = self.header + self.euro + self.dollar
        actual = self.header + self.yen + self.dollar
        with self.assertRaisesRegex(ValueError, "Multiple local currencies"):
            vb.analyze(budget, actual, demo=True)


class TestFlux(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.b,self.a = self.path/"budget.csv",self.path/"actual.csv"
        self.b.write_bytes(PLAN.encode())
        self.a.write_bytes(REAL.encode())
        self.rows = vb.analyze(self.b,self.a)

    def test_output(self):
        r = self.rows
        self.assertEqual(len(r.notes),6)
        self.assertEqual(r.sources[0][r.keys[2]][2],17)
        self.assertEqual(r.sources[0][r.keys[5]][2],17)
        self.assertEqual(r.sources[1][r.keys[2]][2],16)
        with self.assertRaisesRegex(ValueError,"output"):
            r.recalc(strict=True)
        with self.assertRaisesRegex(ValueError,"output"):
            vb.analyze(self.b,self.a,strict=True)

    def test_scope(self):
        r = self.rows
        self.assertEqual(r[3][LOST],-11000)
        self.assertEqual(r[4][NEW],-4800)
        self.assertEqual(r[-1][NEW],9600)
        for i in (3,4,-1):
            self.assertTrue(r.details[i]["flag"])
            self.assertTrue(all(r[i][k]==0 for k in (*BASE,"FX")))
        self.assertEqual(r[0]["Volume"],0)
        self.assertEqual(r[1]["Mix"],0)
        self.assertEqual(r[0]["Price"],2200)
        self.assertEqual(r[0]["FX"],1200)
        self.assertEqual(r[2]["FX"],-300)
        reported = r.recalc(constant=False)
        self.assertNotIn("FX",reported.drivers)
        self.assertEqual(reported[0]["Price"],3400)
        self.assertEqual(vb.summary(reported)["Actual"],vb.summary(r)["Actual"])

    def test_exact_ratio(self):
        for rows in (self.rows,self.rows.recalc(constant=False),self.rows.recalc(filters={"region":"East"})):
            for totals in (vb.summary(rows),rows.margin,*rows):
                self.assertEqual(totals["Budget"]+sum(totals[k] for k in rows.drivers),totals["Actual"])
            for k in rows.drivers:
                self.assertEqual(sum(d["margin"][k] for d in rows.details),rows.margin[k])
        self.assertEqual(self.rows.margin["Budget"],800000)
        self.assertEqual(self.rows.margin["Actual"],633333)
        self.assertIsNone(self.rows.recalc(filters={"department":"Online","region":"East"}).margin)

    def test_strict_cutoffs(self):
        r = self.rows
        r.triage("34","1")
        self.assertFalse(r.details[0]["flag"])
        r.triage(0,10)
        self.assertFalse(r.details[1]["flag"])
        r.triage(0,9)
        self.assertTrue(r.details[1]["flag"])
        self.assertTrue(r.details[3]["flag"])

    def test_slice_audit(self):
        rows = self.rows
        rows.comments[rows.keys[0]] = ("=literal","Timing","Sam")
        self.b.write_text("changed")
        result = rows.recalc(filters={"department":"Shop","region":"East"})
        self.assertEqual(len(result),5)
        self.assertEqual(dict(result.audit())["Budget SHA-256"],hashlib.sha256(PLAN.encode()).hexdigest())
        path = self.path/"bridge.xlsx"
        vb.excel(result,path)
        wb = load_workbook(path)
        detail = wb["Item detail"]
        data = dict(zip([c.value for c in detail[1]],detail[2]))
        self.assertEqual(data["Commentary"].data_type,"s")
        self.assertEqual(data["Owner"].value,"Sam")
        self.assertTrue(dict(wb["Audit & Metadata"].values)["Profit tie-out"].startswith("PASS"))
        wb.close()
        vb.pdf(result,self.path/"bridge.pdf")

    @unittest.skipUnless(os.getenv("VB_UI_TEST"),"requires TkDnD")
    def test_review_ui(self):
        from tkinterdnd2 import TkinterDnD
        from variance_desktop import Dashboard
        import tkinter as tk
        from tkinter import ttk
        root = TkinterDnD.Tk()
        self.addCleanup(root.destroy)
        ui = Dashboard(root)
        ui.choose(0,self.b)
        ui.choose(1,self.a)
        ui.mode(True)
        root.update()
        self.assertTrue(ui.margin)
        ui.only.set(True)
        ui.detail()
        self.assertEqual(len(ui.table.get_children()),3)
        ui.table.selection_set("3")
        ui.edit()
        dialog = next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        widgets = dialog.winfo_children()
        next(w for w in widgets if isinstance(w,tk.Text)).insert("1.0","Reviewed")
        next(w for w in widgets if isinstance(w,ttk.Combobox)).set("Monitor")
        next(w for w in widgets if isinstance(w,tk.Button) and w["text"]=="Save review").invoke()
        ui.refresh({"region":"West"})
        self.assertEqual(len(ui.rows),3)
        self.assertIn(("Reviewed","Monitor",""),ui.rows.comments.values())
        ui.fx.set(False)
        ui.refresh()
        self.assertNotIn("FX",ui.rows.drivers)
        ui.toggle()
        root.update()

