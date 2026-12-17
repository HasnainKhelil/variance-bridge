import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import variance_desktop as app


class DesktopTests(unittest.TestCase):
    def test_balances(self):
        series = list(app.amounts(app.demo()))
        self.assertEqual([r[-1] for r in series],
                         [1360000, 1354000, 1490000, 1609000, 1582000, 1567000, 1567000])

    def test_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext, signature in (("pdf", b"%PDF"), ("md", b"# Budget"), ("xlsx", b"PK")):
                path = Path(folder)/("report."+ext)
                app.export(app.demo(), path)
                self.assertTrue(path.read_bytes().startswith(signature))

    def test_failed_export_preserves_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"file.csv"
            path.write_text("original")
            with self.assertRaises(ValueError):
                app.export(app.demo(), path)
            self.assertEqual(path.read_text(), "original")

    @unittest.skipUnless(os.getenv("VB_UI_TEST"), "requires a display and TkDnD")
    def test_window(self):
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
        self.addCleanup(root.destroy)
        ui = app.Dashboard(root)
        ui.choose(0, "budget.csv")
        self.assertFalse(ui.rows)
        ui.choose(1, "actual.csv")
        root.update()
        self.assertEqual(ui.rows, app.demo())
        ui.select(SimpleNamespace(x=ui.canvas.winfo_width()//2))
        self.assertEqual(ui.active, "Mix")
        self.assertEqual(len(ui.table.get_children()), 6)
        ui.toggle()
        root.update()
        self.assertTrue(ui.dark)
        with patch.object(app.messagebox, "showerror") as error:
            ui.choose(1, "budget.csv")
            error.assert_called_once()
            self.assertFalse(ui.rows)
        ui.reset()
        self.assertEqual(ui.rows, app.demo())
