"""Local desktop workspace for Variance Bridge."""
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import variance_bridge as vb
from variance_import import FIELDS, BUCKETS, MappingCancelled


def demo():
    return vb.bridge(*(vb.read_rows(x.splitlines()) for x in vb.DEMO))


def amounts(rows):
    s = vb.summary(rows)
    running = s["Budget"]
    for key in ("Budget", *vb.DRIVERS, "Actual"):
        end = running + s[key] if key in vb.DRIVERS else s[key]
        yield key, s[key], running, end
        running = end


def pdf(rows, path):
    """One-page executive reconciliation. Item lines are available in Excel."""
    from reportlab.pdfgen.canvas import Canvas
    doc = Canvas(str(path), pagesize=(600, 800))
    doc.setTitle("Variance Bridge | Profit reconciliation")
    doc.setFillColorRGB(.06, .14, .22)
    doc.rect(0, 640, 600, 160, fill=1, stroke=0)
    doc.setFillColorRGB(.40, .92, .80)
    doc.setFont("Helvetica-Bold", 12)
    doc.drawString(44, 751, "VARIANCE BRIDGE    /    PROFIT RECONCILIATION")
    s = vb.summary(rows)
    doc.setFillColorRGB(1, 1, 1)
    doc.setFont("Helvetica-Bold", 24)
    doc.drawString(44, 694, "Net change    " + vb.money(s["Actual"]-s["Budget"]))
    doc.setFont("Helvetica-Bold", 11)
    doc.setFillColorRGB(.31, .39, .48)
    doc.drawString(44, 590, "DRIVER")
    doc.drawRightString(342, 590, "PROFIT IMPACT")
    doc.drawRightString(556, 590, "RUNNING PROFIT")
    for i, (key, value, _, end) in enumerate(amounts(rows)):
        y = 545 - 60*i
        doc.setStrokeColorRGB(.85, .89, .92)
        doc.line(44, y-19, 556, y-19)
        doc.setFillColorRGB(.08, .17, .26)
        doc.setFont("Helvetica-Bold", 13)
        doc.drawString(44, y, key)
        doc.drawRightString(556, y, vb.money(end))
        if key in vb.DRIVERS:
            doc.setFillColorRGB(*((.02, .44, .37) if value >= 0 else (.74, .22, .20)))
            doc.drawRightString(342, y, vb.money(value))
    doc.setFont("Helvetica", 11)
    doc.setFillColorRGB(.22, .30, .39)
    doc.drawString(44, 106, "Positive effects improve profit. Negative effects reduce profit.")
    doc.drawString(44, 84, f"{len(rows)} item lines included. Amounts use the source currency.")
    doc.save()


def export(rows, path):
    path = Path(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / path.name
        if path.suffix.lower() == ".xlsx":
            vb.excel(rows, target)
        elif path.suffix.lower() == ".pdf":
            pdf(rows, target)
        elif path.suffix.lower() == ".md":
            target.write_text(vb.markdown(rows), encoding="utf-8")
        else:
            raise ValueError("Choose .xlsx, .pdf or .md")
        os.replace(target, path)


class Dashboard:
    def __init__(self, root):
        self.root = root
        root.title("Variance Bridge")
        root.geometry("1080x700")
        root.minsize(820, 560)
        self.mappings = {}
        self.dark = False
        self.paths = [None, None]
        self.rows = demo()
        self.active = "Volume"
        self.draw()

    def label(self, parent, text, size=10, color=None, bold=False, **opts):
        return tk.Label(parent, text=text, fg=color or self.ink, bg=parent["bg"],
                        font=("Segoe UI", size, "bold" if bold else "normal"), **opts)

    def button(self, parent, text, action, primary=False):
        return tk.Button(parent, text=text, command=action, relief="flat", bd=0,
                         bg="#097864" if primary else self.panel,
                         fg="white" if primary else self.ink, cursor="hand2",
                         activebackground="#9ce8d5", activeforeground="#102639",
                         padx=13, pady=7, font=("Segoe UI", 10, "bold"))

    def draw(self):
        for child in self.root.winfo_children():
            child.destroy()
        self.bg, self.panel, self.ink, self.soft, self.good, self.bad, self.blue = (
            ("#0b1827", "#14283d", "#eef6ff", "#abc0d3", "#5de2bf", "#ff9382", "#8cbcff")
            if self.dark else
            ("#edf2f7", "#ffffff", "#132b42", "#52677b", "#087960", "#bf473b", "#326bc1"))
        self.root.configure(bg=self.bg)
        page = tk.Frame(self.root, bg=self.bg)
        page.pack(fill="both", expand=True, padx=22, pady=14)
        top = tk.Frame(page, bg=self.bg)
        top.pack(fill="x")
        self.label(top, "Variance Bridge", 19, bold=True).pack(side="left")
        for caption, fn in (("Light mode" if self.dark else "Dark mode", self.toggle),
                            ("Load demo", self.reset)):
            self.button(top, caption, fn).pack(side="right", padx=3)
        files = tk.Frame(page, bg=self.bg)
        files.pack(fill="x", pady=10)
        for i, title in enumerate(("Budget", "Actual")):
            path = self.paths[i]
            text = Path(path).name if path else "Drop CSV or browse"
            if len(text) > 28:
                text = text[:12] + "..." + text[-12:]
            btn = self.button(files, title + "   /   " + text, lambda i=i: self.choose(i))
            btn.pack(side="left", fill="x", expand=True, padx=3)
            if hasattr(btn, "drop_target_register"):
                btn.drop_target_register("DND_Files")
                btn.dnd_bind("<<Drop>>", lambda e, i=i: self.drop(e, i))
        if not self.rows:
            self.label(page, "Choose both CSVs to calculate the bridge.", 14).pack(pady=30)
            self.label(page, "Required columns    category, item, quantity, rate, output").pack()
            return
        footer = tk.Frame(page, bg=self.bg)
        footer.pack(side="bottom", fill="x", pady=(9, 0))
        for ext in ("xlsx", "pdf", "md"):
            self.button(footer, {"xlsx":"Export Excel", "pdf":"PDF", "md":"Markdown"}[ext],
                        lambda ext=ext: self.save(ext), ext=="xlsx").pack(side="right", padx=3)
        source = "Your CSVs" if self.paths[0] else "Roastery demo"
        self.label(footer, f"{source}   /   {len(self.rows)} items   /   Local only", 9, self.soft).pack(side="left")
        s = vb.summary(self.rows)
        delta = s["Actual"] - s["Budget"]
        cards = tk.Frame(page, bg=self.bg)
        cards.pack(fill="x")
        for title, val in (("BUDGET", s["Budget"]), ("ACTUAL", s["Actual"]), ("NET CHANGE", delta)):
            box = tk.Frame(cards, bg=self.panel, padx=15, pady=7)
            box.pack(side="left", fill="both", expand=True, padx=3)
            tone = self.ink if title != "NET CHANGE" else self.good if val >= 0 else self.bad
            self.label(box, title, 9, self.soft, True).pack(anchor="w")
            self.label(box, vb.money(val), 17, tone, True).pack(anchor="w")
        self.canvas = tk.Canvas(page, bg=self.panel, highlightthickness=0, height=225)
        self.canvas.pack(fill="both", expand=True, padx=3, pady=9)
        self.canvas.bind("<Configure>", self.chart)
        self.canvas.bind("<Button-1>", self.select)
        self.canvas.bind("<Motion>", self.hover)
        self.note = self.label(page, "", 10, self.soft, True)
        self.note.pack(anchor="w")
        area = tk.Frame(page, bg=self.panel)
        area.pack(fill="both", expand=True, padx=3)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=self.panel, fieldbackground=self.panel,
                        foreground=self.ink, rowheight=24, borderwidth=0)
        style.configure("Treeview.Heading", background=self.bg, foreground=self.ink, relief="flat")
        style.map("Treeview", background=[("selected", "#136e69")], foreground=[("selected", "white")])
        self.table = ttk.Treeview(area, columns=("Category", "Item", "Budget", "Actual", "Impact"),
                                  show="headings", height=4)
        scroll = ttk.Scrollbar(area, command=self.table.yview)
        scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(fill="both", expand=True)
        for i, col in enumerate(self.table["columns"]):
            self.table.heading(col, text=col)
            self.table.column(col, width=135 if i != 1 else 190, anchor="w" if i < 2 else "e")
        self.detail()

    def detail(self):
        key = self.active
        self.note.configure(text=f"{key} by item    /    Largest amounts first    /    Select a bar to explore")
        self.table.heading("Impact", text=key + " amount")
        self.table.delete(*self.table.get_children())
        for row in sorted(self.rows, key=lambda r: abs(r[key]), reverse=True):
            self.table.insert("", "end", values=(row["Category"], row["Item"],
                              *[vb.money(row[k]) for k in ("Budget", "Actual", key)]))

    def chart(self, event=None):
        cv = self.canvas
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        series = list(amounts(self.rows))
        ends = [x[3] for x in series]
        spread = max(1, max(ends)-min(ends))
        low = max(0, min(ends)-spread*.18) if min(ends)>0 else min(ends)
        high = min(0, max(ends)+spread*.18) if max(ends)<0 else max(ends)
        def y(n):
            return 51+(high-n)*(h-90)/max(1, high-low)
        cv.create_text(16, 16, text="PROFIT BRIDGE", anchor="w", fill=self.soft,
                       font=("Segoe UI", 10, "bold"))
        self.tip = cv.create_text(w-16, 16, anchor="e", fill=self.soft, font=("Segoe UI", 9),
                                  text="Hover for running profit")
        base = max(low, min(0, high))
        cv.create_line(10, y(base), w-10, y(base), fill=self.soft, dash=(2, 5))
        for i, (key, val, start, end) in enumerate(series):
            x, pad = (i+.5)*w/7, w/22
            total = key not in vb.DRIVERS
            top, bottom = sorted((y(base if total else start), y(end)))
            color = self.blue if total else self.good if val >= 0 else self.bad
            if i < 6:
                cv.create_line(x+pad, y(end), x+w/7-pad, y(end), fill=self.soft, dash=(3, 3))
            cv.create_rectangle(x-pad, top, x+pad, max(top+2, bottom), fill=color, outline="")
            cv.create_text(x, top-12, text=vb.money(val), fill=color, font=("Segoe UI", 9, "bold"))
            cv.create_text(x, h-19, text=key, fill=self.ink, font=("Segoe UI", 10, "bold"))
            if key == self.active:
                cv.create_line(x-pad, h-3, x+pad, h-3, fill=color, width=3)

    def point(self, event):
        return list(amounts(self.rows))[max(0, min(6, event.x*7//self.canvas.winfo_width()))]

    def hover(self, event):
        key, val, _, end = self.point(event)
        self.canvas.configure(cursor="hand2")
        self.canvas.itemconfigure(self.tip, text=f"{key}   {vb.money(val)}     /     Running profit   {vb.money(end)}")

    def select(self, event):
        self.active = self.point(event)[0]
        self.chart()
        self.detail()

    def toggle(self):
        self.dark = not self.dark
        self.draw()

    def reset(self):
        self.paths = [None, None]
        self.rows = demo()
        self.draw()

    def drop(self, event, index):
        files = self.root.tk.splitlist(event.data)
        if len(files) == 1:
            self.root.after_idle(self.choose, index, files[0])
        else:
            messagebox.showwarning("CSV input", "Drop one file on each button.")

    def map_columns(self, source, names, chosen):
        # Replace the stale dashboard with an inline form while the import waits.
        for widget in self.root.winfo_children():
            widget.destroy()
        box = tk.Frame(self.root, bg=self.panel, padx=26, pady=20)
        box.pack(expand=True)
        self.label(box, "Column Mapper", 17, bold=True).grid(row=0, columnspan=2, sticky="w")
        self.label(box, source, 10, self.soft, wraplength=520).grid(row=1, columnspan=2, sticky="w")
        controls = {}
        fallback = "Use quantity"
        while fallback in names:
            fallback += " *"
        for i, field in enumerate(FIELDS, 2):
            self.label(box, field.title(), bold=True).grid(row=i, column=0, sticky="w", padx=(0, 24))
            choices = names + ([fallback] if field == "output" else [])
            combo = ttk.Combobox(box, state="readonly", values=choices, width=36)
            combo.grid(row=i, column=1, pady=6)
            combo.set(chosen.get(field, "") or (fallback if field == "output" else ""))
            controls[field] = combo
        error = self.label(box, "", 10, self.bad)
        error.grid(row=7, columnspan=2)
        done = tk.BooleanVar(self.root)
        result = {}

        def apply():
            values = {key: widget.get() for key, widget in controls.items()}
            if not all(values.values()) or len(set(values.values())) != len(values):
                error.configure(text="Select a different header for each field.")
                return
            if values["output"] == fallback:
                values["output"] = None
            result.update(values)
            done.set(True)

        self.button(box, "Cancel", lambda: done.set(False)).grid(row=8, column=0)
        self.button(box, "Continue", apply, True).grid(row=8, column=1, sticky="e")
        self.root.wait_variable(done)
        box.destroy()
        if not result:
            raise MappingCancelled
        return result

    def map_categories(self, unknown):
        win = tk.Toplevel(self.root, bg=self.bg)
        win.title("Category Mapping")
        win.transient(self.root)
        win.resizable(False, False)
        self.label(win, "Category Mapping", 16, bold=True).pack(anchor="w", padx=20, pady=(18, 4))
        self.label(win, "Choose how each label affects profit in both files.", 10, self.soft).pack(
            anchor="w", padx=20, pady=(0, 12))
        outer = tk.Frame(win, bg=self.panel)
        outer.pack(fill="x", padx=18)
        cv = tk.Canvas(outer, width=456, height=min(285, 46*len(unknown)), bg=self.panel,
                       highlightthickness=0)
        scroll = ttk.Scrollbar(outer, command=cv.yview)
        scroll.pack(side="right", fill="y")
        cv.configure(yscrollcommand=scroll.set)
        cv.pack(side="left")
        inner = tk.Frame(cv, bg=self.panel)
        cv.create_window(0, 0, anchor="nw", window=inner)
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        controls = {}
        for i, (key, label) in enumerate(unknown.items()):
            self.label(inner, label, 10, bold=True, wraplength=235, justify="left").grid(
                row=i, column=0, padx=12, pady=8, sticky="w")
            combo = ttk.Combobox(inner, values=list(BUCKETS), state="readonly", width=19)
            combo.grid(row=i, column=1, padx=12, pady=8)
            controls[key] = combo
        remember = tk.BooleanVar(win)
        tk.Checkbutton(win, text="Remember mapping for this session", variable=remember,
                       bg=self.bg, fg=self.ink, selectcolor=self.panel,
                       activebackground=self.bg, activeforeground=self.ink).pack(
                           anchor="w", padx=16, pady=8)
        error = self.label(win, "", 10, self.bad)
        error.pack()
        result = {}

        def apply():
            choices = {key: combo.get() for key, combo in controls.items()}
            if not all(choices.values()):
                error.configure(text="Choose a bucket for every label.")
                return
            result.update(choices)
            if remember.get():
                self.mappings.update(choices)
            win.destroy()

        self.button(win, "Cancel", win.destroy).pack(side="left", padx=18, pady=12)
        self.button(win, "Apply mappings", apply, True).pack(side="right", padx=18, pady=12)
        win.bind("<Escape>", lambda e: win.destroy())
        win.grab_set()
        self.root.wait_window(win)
        if not result:
            raise MappingCancelled
        return result


    def choose(self, index, path=None):
        path = path or filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        previous = self.paths.copy(), self.rows
        self.paths[index] = path
        self.rows = []
        try:
            if Path(path).suffix.lower() != ".csv":
                raise ValueError("Choose a CSV file.")
            if all(self.paths):
                if Path(path).samefile(self.paths[1-index]):
                    raise ValueError("Choose separate budget and actual files.")
                self.rows = vb.analyze(*self.paths, categories=self.mappings,
                                       column_mapper=self.map_columns,
                                       category_mapper=self.map_categories)
        except MappingCancelled:
            self.paths, self.rows = previous
        except (ValueError, OSError) as exc:
            self.paths[index] = None
            messagebox.showerror("Check your CSV files", str(exc))
        self.draw()

    def save(self, ext):
        path = filedialog.asksaveasfilename(defaultextension="."+ext,
            initialfile="bridge."+ext, filetypes=[(ext.upper(), "*."+ext)])
        if path:
            try:
                if Path(path).suffix.lower() != "."+ext:
                    raise ValueError("Use the selected file extension.")
                export(self.rows, path)
            except Exception as exc:
                messagebox.showerror("Export failed", str(exc))


def main():
    from tkinterdnd2 import TkinterDnD
    root = TkinterDnD.Tk()
    app = Dashboard(root)
    if "--self-test" in sys.argv:
        root.update()
        app.toggle()
        root.update()
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ("pdf", "md", "xlsx"):
                export(app.rows, Path(tmp)/("demo."+ext))
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
