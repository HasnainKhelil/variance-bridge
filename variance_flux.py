"""Exact signed-cents and ratio bridges with immutable input snapshots."""
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
from decimal import Decimal
from variance_import import load_pair

VERSION = "0.4.1"
BASE = ("Price", "Volume", "Mix", "Yield", "Efficiency")
NEW, LOST = "New / Unbudgeted", "Discontinued / Canceled"
DRIVERS = (*BASE, NEW, LOST, "FX")
CLASSES = ("Action Required", "Monitor", "One-Off", "Timing", "No Action")
ZERO = F(), F(), F()


def money(n):
    return f"{'-' if n < 0 else ''}{abs(n)//100:,}.{abs(n)%100:02d}"


def pp(n):
    return f"{n/10000:,.4f}"


def threshold(value):
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError("Thresholds must be finite and nonnegative.")
    return F(number)


def summary(rows):
    return {k: sum(row.get(k, 0) for row in rows)
            for k in ("Budget", *drivers(rows), "Actual")}


def drivers(rows):
    if hasattr(rows, "drivers"):
        return rows.drivers
    return BASE + tuple(k for k in DRIVERS[5:] if any(r.get(k) for r in rows))


class Report(list):
    def __init__(self, sources, *, strict=False, constant=True, absolute=5000,
                 percent=5, filters=None, comments=None):
        super().__init__()
        self.sources = sources
        self.strict, self.constant = strict, constant
        self.filters = dict(filters or {})
        self.comments = comments if comments is not None else {}
        self.notes, self.keys, self.details = [], [], []
        self.time = datetime.now(timezone.utc)
        self.dimensions = defaultdict(set)
        self.has_fx = False
        for ledger in sources:
            if strict and getattr(ledger, "errors", []):
                raise ValueError(ledger.errors[0])
            self.notes.extend(getattr(ledger, "notes", []))
            for info in getattr(ledger, "info", {}).values():
                for k, v in info["dims"].items():
                    self.dimensions[k].add(v)
        for k,v in self.filters.items():
            if v not in self.dimensions.get(k, set()):
                raise ValueError(f"Invalid slice {k}={v}")
        self.calculate()
        self.triage(absolute, percent)
        self.ratio()

    def recalc(self, **changes):
        settings = dict(strict=self.strict, constant=self.constant, absolute=self.absolute,
                        percent=self.percent, filters=self.filters, comments=self.comments)
        settings.update(changes)
        return Report(self.sources, **settings)

    def calculate(self):
        matched = {}
        for i, ledger in enumerate(self.sources):
            for key, values in ledger.items():
                info = getattr(ledger, "info", {}).get(key, {})
                if all(info.get("dims", {}).get(k) == v for k,v in self.filters.items()):
                    matched.setdefault(key, [(ZERO, {}), (ZERO, {})])[i] = (values, info)
        totals = defaultdict(F)
        for key, ((b,_),(a,_)) in matched.items():
            if b[0]*b[1] and a[0]*a[1]:
                totals[0,key[0]] += b[0]
                totals[1,key[0]] += a[0]
        # A single rate covers both periods of this item, never another item.
        unconverted = set()
        for key, ((b,bi),(a,ai)) in matched.items():
            category, item = key[:2]
            q,p,out = map(F,b)
            units,rate,made = map(F,a)
            sign = 1 if category=="sales" else -1
            bf, af = bi.get("fx"), ai.get("fx")
            if bi and ai and bi["currency"] and ai["currency"] and bi["currency"] != ai["currency"]:
                raise ValueError(f"{item}: local currencies differ. Convert to one currency first.")
            currency = bi.get("currency") or ai.get("currency")
            if bf is not None or af is not None:
                self.has_fx = True
            elif currency:
                unconverted.add(currency)
                if len(unconverted) > 1:
                    codes = ", ".join(sorted(unconverted))
                    raise ValueError(
                        f"Multiple local currencies without conversion ({codes}). "
                        "Provide fx_rate or convert the amounts to one reporting currency."
                    )
                self.notes.append(f"{item}: no conversion supplied, assumed reporting currency.")
            if (bf is None) != (af is None) and bi and ai:
                self.notes.append(f"{item}: single FX rate used for both periods.")
            bf, af = bf or af or F(1), af or bf or F(1)
            start = round(sign*q*p*bf*100)
            end = round(sign*units*rate*af*100)
            row = dict.fromkeys(DRIVERS, 0)
            row.update(Category=category, Item=item, Budget=start, Actual=end)
            status = ""
            if not q*p or not units*rate:
                if units*rate or (key not in self.sources[0]):
                    status = NEW
                elif q*p or (key not in self.sources[1]):
                    status = LOST
                if status:
                    row[status] = end-start
            else:
                def standard(n):
                    return round(sign*n*p*bf*100)
                revised = q*totals[1,category]/totals[0,category]
                allowed = revised if sign==1 else (q*made/out if out else units)
                flex, used = standard(allowed), standard(units)
                if self.constant:
                    row["FX"] = round(sign*units*rate*(af-bf)*100)
                row["Price"] = end-used-row["FX"]
                row["Volume"] = flex-start
                if sign==1:
                    row["Mix"] = used-flex
                elif category=="material":
                    row["Mix"] = used-standard(revised)
                    row["Yield"] = standard(revised)-flex
                else:
                    row["Efficiency"] = used-flex
            self.append(row)
            self.keys.append(key)
            self.details.append(dict(status=status, budget=bi, actual=ai, bf=bf, af=af))
        self.drivers = BASE + tuple(k for k in (NEW,LOST) if any(
            d["status"]==k for d in self.details)) + (("FX",) if self.constant and self.has_fx else ())

    def triage(self, absolute, percent):
        amount, pct = threshold(absolute), threshold(percent)
        self.absolute, self.percent = str(absolute), str(percent)
        for row, detail in zip(self,self.details):
            delta = row["Actual"]-row["Budget"]
            ratio = F(abs(delta)*100,abs(row["Budget"])) if row["Budget"] else None
            detail.update(delta=delta, pct=ratio, flag=bool(detail["status"]) or
                          (abs(delta)>amount*100 and ratio is not None and ratio>pct))

    def ratio(self):
        # Exact identity: dM = (dProfit - M0*dSales) / Sales1.
        # Round cumulative positions in 0.0001 percentage points.
        s = summary(self)
        sales = [r for r in self if r["Category"]=="sales"]
        b, a = (sum(r[k] for r in sales) for k in ("Budget","Actual"))
        self.margin = None
        if not b or not a:
            return
        initial = F(s["Budget"],b)
        level = initial*1000000
        self.margin = {"Budget":round(level),"Actual":round(F(s["Actual"]*1000000,a))}
        for k in self.drivers:
            before = round(level)
            for r,d in zip(self,self.details):
                prior = round(level)
                revenue = r[k] if r["Category"]=="sales" else 0
                level += (r[k]-initial*revenue)*1000000/a
                d.setdefault("margin",{})[k] = round(level)-prior
            self.margin[k] = round(level)-before

    def audit(self):
        s = summary(self)
        yield "Variance Bridge", VERSION
        yield "Run UTC", self.time.isoformat()
        yield "Run local", self.time.astimezone().isoformat()
        for label, src in zip(("Budget","Actual"),self.sources):
            name, digest = getattr(src,"source",None) or ("In-memory data","Unavailable")
            yield label, name
            yield label+" SHA-256", digest
            yield label+" rows", str(len(src))
            for k,v in getattr(src,"columns",{}).items():
                yield label+" column "+k, v or "Sales quantity fallback"
            for k,v in getattr(src,"mapping",{}).items():
                yield label+" category", f"{k} -> {v}"
        yield "Output policy", "Strict" if self.strict else "File sales quantity fallback"
        for note in self.notes:
            yield "Import note", note
        yield "Slice", ", ".join(f"{k}={v}" for k,v in self.filters.items()) or "All"
        yield "FX convention", "Reporting units per local unit. Missing both rates means 1. No live conversion."
        yield "FX", ("Separate" if self.constant else "Included in price") if self.has_fx else "No rates"
        yield "Materiality", f"> {self.absolute} AND > {self.percent}% or new/discontinued"
        yield "Items flagged", f"{sum(d['flag'] for d in self.details)} of {len(self)}"
        yield "Margin basis", "(Driver profit - budget margin x driver revenue) / actual revenue"
        for label, data, fmt in (("Profit",s,money), ("Margin (%)",self.margin,pp)):
            if data is None:
                yield label, "N/A - zero budget or actual sales"
                continue
            change = sum(data[k] for k in self.drivers)
            ok = data["Budget"]+change==data["Actual"]
            yield label+" tie-out", f"{'PASS' if ok else 'FAIL'}   {fmt(data['Budget'])} + ({fmt(change)}) = {fmt(data['Actual'])}"


def bridge(budget, actual, **settings):
    return Report((budget,actual), **settings)


def analyze(budget, actual, **options):
    settings = {k:options.pop(k) for k in ("constant","filters","absolute","percent","comments") if k in options}
    return Report(load_pair(budget,actual,**options), strict=options.get("strict",False), **settings)
