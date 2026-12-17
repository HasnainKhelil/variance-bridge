import os
import tempfile
import unittest
from pathlib import Path
from fractions import Fraction
from openpyxl import load_workbook

import variance_bridge as vb
from variance_import import ALIASES


class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b = Path(tmp.name)/"b.csv"
        self.a = Path(tmp.name)/"a.csv"
        self.b.write_text(" Type ,Code,UNITS,Unit_Cost,Note\nFreight,X,3,2,z\n")
        self.a.write_text("category,SKU,qty,PRICE\n FREIGHT ,X,4,3\nrev,Y,1,20\n")

    def test_aliases(self):
        for alias, target in ALIASES.items():
            row = vb.read_rows([" CATEGORY ,Description,Qty,unit_price",
                                f" {alias.upper()} ,Test,2,3"])
            self.assertIn((target, "Test"), row)
            self.assertEqual(row[target, "Test"][2], 0)

    def test_callbacks(self):
        def categories(unknown):
            self.assertEqual(unknown, {"freight": "Freight"})
            return {"freight":"overhead"}

        def columns(source, names, chosen):
            self.assertIn("Budget", source)
            return dict(chosen, item="Code")

        rows = vb.analyze(self.b, self.a, column_mapper=columns, category_mapper=categories)
        self.assertEqual(rows, vb.analyze(self.b, self.a, categories={"freight":"overhead"},
                                          budget_columns={"item":"Code"}))
        self.assertEqual(rows[0]["Volume"], -200)
        self.assertEqual(rows[0]["Price"], -400)
        self.assertEqual(rows[1]["Budget"], 0)
        self.assertEqual(rows[1]["Actual"], 2000)
        path = self.a.with_suffix(".xlsx")
        vb.excel(rows, path)
        book = load_workbook(path)
        self.assertEqual(book.sheetnames, ["Profit bridge", "Item detail", "Audit & Metadata"])
        self.assertEqual(book.active["D9"].value, 8)
        self.assertEqual(book["Item detail"]["A2"].value, "overhead")
        book.close()

    def test_zero_and_missing(self):
        for category in ("sales","labor","material","overhead"):
            for q in (0, 3):
                for a in (0, 5):
                    for out in (0, 9):
                        b = {(category,"a"):(Fraction(q), Fraction("1.015"), Fraction(out))}
                        actual = {(category,"a"):(Fraction(a), Fraction("2.035"), Fraction(a))}
                        for left, right in ((b,actual), ({},actual), (b,{})):
                            row, = vb.bridge(left,right)
                            self.assertEqual(row["Actual"]-row["Budget"],
                                             sum(row[k] for k in vb.DRIVERS))

    def test_header_only(self):
        self.b.write_text("category,name,qty,price\n")
        rows = vb.analyze(self.b,self.a,categories={"freight":"labor"})
        self.assertEqual(vb.summary(rows)["Budget"],0)
        self.assertEqual(vb.summary(rows)["Actual"],800)

    def test_ambiguous(self):
        with self.assertRaisesRegex(ValueError, "map item"):
            vb.read_rows(["category,sku,name,units,price","rev,A,B,1,2"])

    @unittest.skipUnless(os.getenv("VB_UI_TEST"), "requires TkDnD")
    def test_mapping_controls(self):
        from tkinterdnd2 import TkinterDnD
        import tkinter as tk
        from tkinter import ttk
        from variance_desktop import Dashboard
        root = TkinterDnD.Tk()
        self.addCleanup(root.destroy)
        ui = Dashboard(root)
        ui.toggle()
        ui.choose(0, self.b)

        def children(parent):
            for child in parent.winfo_children():
                yield child
                yield from children(child)

        def select():
            widgets = list(children(root))
            for w in widgets:
                if isinstance(w, ttk.Combobox) and not w.get():
                    w.set("Code" if "Code" in w["values"] else "overhead")
                if isinstance(w, tk.Checkbutton):
                    w.invoke()
            for w in widgets:
                if isinstance(w, tk.Button) and w["text"] in ("Continue", "Apply mappings"):
                    if w["text"] == "Continue":
                        root.after(150,select)
                    w.invoke()
                    return
        root.after(150, select)
        ui.choose(1, self.a)
        self.assertEqual(ui.mappings, {"freight":"overhead"})
        self.assertEqual(vb.summary(ui.rows)["Actual"],800)
        ui.reset()
        self.assertEqual(vb.summary(ui.rows)["Actual"],1567000)
        self.assertTrue(ui.dark)
