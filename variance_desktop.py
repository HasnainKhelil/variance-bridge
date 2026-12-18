"""Local desktop workspace for Variance Bridge."""
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import variance_bridge as vb
from variance_import import FIELDS, BUCKETS, MappingCancelled


from variance_flux import CLASSES, NEW, LOST, VERSION, pp, Report
from variance_reports import pdf, review


def demo():
    return vb.analyze(*vb.DEMO,demo=True)


def amounts(rows, margin=False):
    s = rows.margin if margin else vb.summary(rows)
    running = s["Budget"]
    for key in ("Budget", *rows.drivers, "Actual"):
        end = running + s[key] if key in rows.drivers else s[key]
        yield key, s[key], running, end
        running = end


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
        root.title(f"Variance Bridge {VERSION}")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.dirty = set()
        root.geometry("1080x700")
        root.minsize(820, 560)
        self.mappings = {}
        self.dark = False
        self.paths = [None, None]
        self.rows = demo()
        self.active = "Volume"
        self.margin = False
        self.strict = tk.BooleanVar(root)
        self.fx = tk.BooleanVar(root,True)
        self.only = tk.BooleanVar(root)
        self.absolute = tk.StringVar(root,"5000")
        self.percent = tk.StringVar(root,"5")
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
        self.check(top,"Strict output",self.strict,self.refresh if isinstance(self.rows,Report) else None)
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
        if not isinstance(self.rows,Report):
            self.label(page, "Choose both CSVs to calculate the bridge.", 14).pack(pady=30)
            self.label(page, "Required columns    category, item, quantity, rate   /   output optional").pack()
            return
        self.controls(page)
        if not self.rows:
            return
        footer = tk.Frame(page, bg=self.bg)
        footer.pack(side="bottom", fill="x", pady=(9, 0))
        for ext in ("xlsx", "pdf", "md"):
            self.button(footer, {"xlsx":"Export Excel", "pdf":"PDF", "md":"Markdown"}[ext],
                        lambda ext=ext: self.save(ext), ext=="xlsx").pack(side="right", padx=3)
        source = "Your CSVs" if self.paths[0] else "Roastery demo"
        self.label(footer, f"{source}   /   {len(self.rows)} items   /   Exports include all items in slice", 9, self.soft).pack(side="left")
        s = self.rows.margin if self.margin else vb.summary(self.rows)
        delta = s["Actual"] - s["Budget"]
        cards = tk.Frame(page, bg=self.bg)
        cards.pack(fill="x")
        for title, val in (("BUDGET", s["Budget"]), ("ACTUAL", s["Actual"]), ("NET CHANGE", delta)):
            box = tk.Frame(cards, bg=self.panel, padx=15, pady=7)
            box.pack(side="left", fill="both", expand=True, padx=3)
            tone = self.ink if title != "NET CHANGE" else self.good if val >= 0 else self.bad
            self.label(box, title, 9, self.soft, True).pack(anchor="w")
            self.label(box, self.amount(val,title!='NET CHANGE'), 17, tone, True).pack(anchor="w")
        self.canvas = tk.Canvas(page, bg=self.panel, highlightthickness=0, height=165)
        self.canvas.pack(fill="both", expand=True, padx=3, pady=5)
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
        cols = ("Item","Materiality","Change","Abs %","Impact","Commentary","Classification","Owner",
                "Category","Budget","Actual","Status","Dimensions")
        self.table = ttk.Treeview(area,columns=cols,show="headings",height=4)
        self.table.tag_configure("flag",foreground=self.bad)
        scroll = ttk.Scrollbar(area,command=self.table.yview)
        scroll.pack(side="right",fill="y")
        horizontal = ttk.Scrollbar(area,orient="horizontal",command=self.table.xview)
        horizontal.pack(side="bottom",fill="x")
        self.table.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set)
        self.table.pack(fill="both",expand=True)
        for col,width in zip(cols,(134,146,102,85,105,186,145,120,115,110,110,180,260)):
            self.table.heading(col,text=col)
            self.table.column(col,width=width,stretch=False,
                              anchor="e" if col in ("Change","Abs %","Impact","Budget","Actual") else "w")
        self.table.bind("<Double-1>",self.edit)
        self.table.bind("<Return>",self.edit)
        self.detail()


    def check(self, parent, text, var, action):
        tk.Checkbutton(parent, text=text, variable=var, command=action, bg=self.bg,
                       fg=self.ink, selectcolor=self.panel, activebackground=self.bg,
                       activeforeground=self.ink, font=("Segoe UI", 9)).pack(side="left", padx=3)

    def refresh(self, filters=None):
        try:
            self.rows = self.rows.recalc(strict=self.strict.get(), constant=self.fx.get(),
                filters=self.rows.filters if filters is None else filters)
        except ValueError as exc:
            self.strict.set(self.rows.strict)
            self.fx.set(self.rows.constant)
            messagebox.showerror("Import settings", str(exc))
        self.draw()

    def slice(self, field, combo, values):
        filters = self.rows.filters.copy()
        if combo.current() == 0:
            filters.pop(field, None)
        else:
            filters[field] = values[combo.current()-1]
        self.refresh(filters)

    def controls(self, page):
        if self.rows.dimensions:
            rail = tk.Frame(page, bg=self.bg)
            rail.pack(fill="x")
            self.button(rail,"Clear filters",lambda:self.refresh({})).pack(side="right")
            canvas = tk.Canvas(rail,height=34,bg=self.bg,highlightthickness=0)
            bar = ttk.Scrollbar(rail,orient="horizontal",command=canvas.xview)
            bar.pack(side="bottom",fill="x")
            canvas.configure(xscrollcommand=bar.set)
            canvas.pack(fill="x",expand=True)
            line = tk.Frame(canvas,bg=self.bg)
            canvas.create_window(0,0,window=line,anchor="nw")
            line.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
            for key, vals in sorted(self.rows.dimensions.items()):
                values = sorted(vals)
                self.label(line,key.title(),9,self.soft,True).pack(side="left",padx=5)
                combo = ttk.Combobox(line,width=15,state="readonly",values=["All"]+[v or "(blank)" for v in values])
                combo.pack(side="left",pady=3)
                combo.current(1+values.index(self.rows.filters[key]) if key in self.rows.filters else 0)
                combo.bind("<<ComboboxSelected>>",lambda e,k=key,v=values:self.slice(k,e.widget,v))
        if not self.rows:
            self.label(page,"No items in this combination. Change or clear the filters.",12).pack(pady=24)
            return
        if self.active not in (*self.rows.drivers,"Budget","Actual"):
            self.active = "Volume"
        if not self.rows.margin:
            self.margin = False
        tools = tk.Frame(page,bg=self.bg)
        tools.pack(fill="x",pady=4)
        for label, mode in (("Profit ($)",False),("Margin (%)",True)):
            b = self.button(tools,label,lambda m=mode:self.mode(m),self.margin==mode)
            b.pack(side="left",padx=2)
            if mode and not self.rows.margin:
                b.configure(state="disabled")
        if self.rows.has_fx:
            self.check(tools,"Constant Currency",self.fx,self.refresh)
        if not self.rows.margin:
            self.label(tools,"Margin unavailable: zero sales",9,self.soft).pack(side="left")
        n = sum("Used file sales" in note for note in self.rows.notes)
        if n:
            self.label(page,f"Output fallback   /   {n} cost rows use their file's total sales quantity. Details in Audit & Metadata.",9,self.blue).pack(anchor="w")
        reviewbar = tk.Frame(page,bg=self.bg)
        reviewbar.pack(fill="x",pady=3)
        for label,var in (("Minimum $",self.absolute),("AND %",self.percent)):
            self.label(reviewbar,label,9,self.soft,True).pack(side="left",padx=4)
            field = ttk.Entry(reviewbar,width=9,textvariable=var)
            field.pack(side="left")
            field.bind("<Return>",lambda e:self.apply())
        self.button(reviewbar,"Apply",self.apply).pack(side="left",padx=6)
        self.check(reviewbar,"Show Material Only",self.only,self.detail)
        self.button(reviewbar,"Edit review",self.edit).pack(side="right")

    def apply(self):
        try:
            self.rows.triage(self.absolute.get(),self.percent.get())
        except (ValueError,ArithmeticError):
            messagebox.showerror("Thresholds","Enter nonnegative numbers for both thresholds.")
            return False
        self.detail()
        return True

    def mode(self, margin):
        self.margin = margin
        self.draw()

    def amount(self, value, total=False):
        if self.margin:
            return pp(value)+("%" if total else " pp")
        return vb.money(value)

    def edit(self, event=None):
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Item review","Select a row to add commentary.")
            return
        i = int(selection[0])
        key = self.rows.keys[i]
        note, kind, owner = review(self.rows,i)
        win = tk.Toplevel(self.root,bg=self.panel)
        win.title("Item review")
        win.transient(self.root)
        win.grab_set()
        self.label(win,key[1],14,bold=True,wraplength=500).pack(anchor="w",padx=16,pady=8)
        self.label(win,"Explanation / Commentary",10,self.soft).pack(anchor="w",padx=16)
        text = tk.Text(win,width=58,height=7,wrap="word",bg=self.bg,fg=self.ink,
                       insertbackground=self.ink,font=("Segoe UI",10))
        text.insert("1.0",note)
        text.pack(padx=16,pady=6)
        self.label(win,"Classification",10,self.soft).pack(anchor="w",padx=16)
        combo = ttk.Combobox(win,values=CLASSES,state="readonly")
        combo.set(kind)
        combo.pack(fill="x",padx=16,pady=5)
        self.label(win,"Owner (optional)",10,self.soft).pack(anchor="w",padx=16)
        entry = ttk.Entry(win)
        entry.insert(0,owner)
        entry.pack(fill="x",padx=16,pady=5)
        def save():
            comment = text.get("1.0","end-1c")
            if len(comment)>32767 or len(entry.get())>32767:
                messagebox.showerror("Review","Excel supports up to 32,767 characters per cell.",parent=win)
                return
            self.dirty.add(key)
            self.rows.comments[key] = (comment,combo.get(),entry.get())
            win.destroy()
            self.detail()
            self.table.selection_set(str(i))
            self.table.see(str(i))
        self.button(win,"Save review",save,True).pack(side="right",padx=16,pady=12)
        self.button(win,"Cancel",win.destroy).pack(side="left",padx=16,pady=12)

    def detail(self):
        key = self.active
        count = sum(d["flag"] for d in self.rows.details)
        self.note.configure(text=f"Item detail   /   {count} flagged   /   {key}   /   Double-click a row to edit")
        use_margin = self.margin and key in self.rows.drivers
        self.table.heading("Impact", text="Impact (pp)" if use_margin else "Impact ($)")
        self.table.delete(*self.table.get_children())
        def impact(i):
            return self.rows.details[i]["margin"][key] if use_margin else self.rows[i][key]
        for i in sorted(range(len(self.rows)),key=lambda i:abs(impact(i)),reverse=True):
            r,d = self.rows[i],self.rows.details[i]
            if self.only.get() and not d["flag"]:
                continue
            pct = f"{float(d['pct']):.2f}%" if d["pct"] is not None else "N/A"
            dims = {**d["budget"].get("dims",{}),**d["actual"].get("dims",{})}
            self.table.insert("", "end",iid=str(i),tags=("flag",) if d["flag"] else (),
                values=(r["Item"],"Material (Flagged)" if d["flag"] else "Below threshold",
                        vb.money(d["delta"]),pct,pp(impact(i)) if use_margin else vb.money(impact(i)),
                        *review(self.rows,i),r["Category"],vb.money(r["Budget"]),vb.money(r["Actual"]),
                        d["status"] or "Comparable",", ".join(f"{k}={v}" for k,v in dims.items())))


    def chart(self, event=None):
        cv = self.canvas
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        series = list(amounts(self.rows,self.margin))
        n = len(series)
        ends = [x[3] for x in series]
        spread = max(1, max(ends)-min(ends))
        low = max(0, min(ends)-spread*.18) if min(ends)>0 else min(ends)
        high = min(0, max(ends)+spread*.18) if max(ends)<0 else max(ends)
        def y(n):
            return 51+(high-n)*(h-90)/max(1, high-low)
        cv.create_text(16, 16, text="MARGIN  /  PP" if self.margin else "PROFIT BRIDGE", anchor="w", fill=self.soft,
                       font=("Segoe UI", 10, "bold"))
        self.tip = cv.create_text(w-16, 16, anchor="e", fill=self.soft, font=("Segoe UI", 9),
                                  text="Hover for running balance")
        base = max(low, min(0, high))
        cv.create_line(10, y(base), w-10, y(base), fill=self.soft, dash=(2, 5))
        for i, (key, val, start, end) in enumerate(series):
            x, pad = (i+.5)*w/n, w/(n*3.2)
            total = key not in vb.DRIVERS
            top, bottom = sorted((y(base if total else start), y(end)))
            color = self.blue if total else self.good if val >= 0 else self.bad
            if i < n-1:
                cv.create_line(x+pad, y(end), x+w/n-pad, y(end), fill=self.soft, dash=(3, 3))
            cv.create_rectangle(x-pad, top, x+pad, max(top+2, bottom), fill=color, outline="")
            cv.create_text(x, top-12, text=self.compact(val,total,w/n), fill=color, font=("Segoe UI", 9, "bold"))
            cv.create_text(x, h-19, text={NEW:"New",LOST:"Discontinued"}.get(key,key), fill=self.ink, font=("Segoe UI", 10, "bold"))
            if key == self.active:
                cv.create_line(x-pad, h-3, x+pad, h-3, fill=color, width=3)

    def compact(self,value,total,width):
        text = self.amount(value,total)
        if len(text)*8 < width:
            return text
        if self.margin:
            return f"{value/10000:.2f}" + ("%" if total else "")
        return f"{value/100:.4g}"

    def point(self, event):
        series = list(amounts(self.rows,self.margin))
        return series[max(0,min(len(series)-1,event.x*len(series)//self.canvas.winfo_width()))]

    def hover(self, event):
        key, val, _, end = self.point(event)
        self.canvas.configure(cursor="hand2")
        self.canvas.itemconfigure(self.tip, text=f"{key}   {self.amount(val,key not in self.rows.drivers)}     /     Running   {self.amount(end,True)}")

    def select(self, event):
        self.active = self.point(event)[0]
        self.chart()
        self.detail()

    def toggle(self):
        self.dark = not self.dark
        self.draw()

    def discard(self):
        return not self.dirty or messagebox.askyesno("Review notes",
            "Some notes have not been exported. Discard them? Choose No to export Excel or PDF first.")

    def close(self):
        if self.discard():
            self.root.destroy()

    def reset(self):
        if not self.discard():
            return
        self.dirty.clear()
        self.paths = [None, None]
        self.rows = demo()
        self.strict.set(False)
        self.fx.set(True)
        self.only.set(False)
        self.margin = False
        self.absolute.set("5000")
        self.percent.set("5")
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
        fallback = "Use total sales quantity"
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
        if not self.discard():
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
                                       strict=self.strict.get(),constant=self.fx.get(),
                                       column_mapper=self.map_columns,
                                       category_mapper=self.map_categories)
                try:
                    self.rows.triage(self.absolute.get(),self.percent.get())
                except (ValueError,ArithmeticError):
                    self.absolute.set("5000")
                    self.percent.set("5")
        except MappingCancelled:
            self.paths, self.rows = previous
            self.draw()
            return
        except (ValueError, OSError) as exc:
            self.paths[index] = None
            messagebox.showerror("Check your CSV files", str(exc))
        self.dirty.clear()
        self.draw()

    def save(self, ext):
        if not self.apply():
            return
        path = filedialog.asksaveasfilename(defaultextension="."+ext,
            initialfile="bridge."+ext, filetypes=[(ext.upper(), "*."+ext)])
        if path:
            try:
                if Path(path).suffix.lower() != "."+ext:
                    raise ValueError("Use the selected file extension.")
                export(self.rows, path)
                if ext in ('xlsx','pdf'):
                    self.dirty.difference_update(self.rows.keys)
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
