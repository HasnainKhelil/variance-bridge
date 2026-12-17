"""CSV resolution shared by the desktop, CLI and Python library."""
import csv
import io
import hashlib
import re
from fractions import Fraction
from pathlib import Path

BUCKETS = {
    "sales": "revenue,income,sales,subscriptions,top line,rev",
    "material": "cogs,materials,material,direct material,inventory,hosting,cloud",
    "labor": "labor,labour,payroll,salaries,wages,staff,personnel,direct labor",
    "overhead": "overhead,opex,marketing,admin,g&a,facilities,expenses,other expense",
}
ALIASES = {key: bucket for bucket, keys in BUCKETS.items() for key in keys.split(",")}
FIELDS = {
    "category": ("category", "type", "bucket", "account type", "group", "class"),
    "item": ("item", "name", "account", "sku", "description"),
    "quantity": ("quantity", "qty", "units"),
    "rate": ("rate", "price", "unit cost", "unit price"),
    "output": ("output", "production output", "units produced"),
}


class MappingCancelled(Exception):
    pass


def norm(value):
    return " ".join(value.strip().lstrip("\ufeff").casefold().split())


def header(value):
    return norm(re.sub(r"[_-]+", " ", value))


def parse(lines, source, columns=None, mapper=None):
    reader = csv.reader(lines, strict=True)
    names = [x.strip().lstrip("\ufeff") for x in next(reader, [])]
    if not names or not all(names) or len(set(names)) != len(names):
        raise ValueError(f"{source}: provide distinct nonempty headers")
    chosen = {}
    for field, aliases in FIELDS.items():
        candidates = [x for x in names if header(x) in aliases]
        exact = [x for x in candidates if header(x) == field]
        if len(exact or candidates) == 1:
            chosen[field] = (exact or candidates)[0]
        elif not candidates and field == "output":
            chosen[field] = None
    for key, value in (columns or {}).items():
        if key not in FIELDS or value not in names:
            raise ValueError(f"{source}: invalid column choice {key}={value}")
        chosen[key] = value
    missing = [k for k in FIELDS if k not in chosen]
    if missing and mapper:
        chosen = mapper(source, names, chosen)
    elif missing:
        raise ValueError(f"{source}: map {', '.join(missing)} from {names} using field=header")
    selected = [chosen[k] for k in FIELDS if chosen[k] is not None]
    if len(set(selected)) != len(selected) or not set(selected) <= set(names):
        raise ValueError(f"{source}: choose distinct columns")
    indexes = [names.index(chosen[k] or chosen["quantity"]) for k in FIELDS]
    extras = {header(x): i for i, x in enumerate(names) if x not in selected}
    if len(extras) != len(names) - len(selected):
        raise ValueError(f"{source}: ambiguous extra column names")
    records = Records()
    records.dimensions = set(extras) - {"currency", "fx rate"}
    records.columns = chosen
    for values in reader:
        if not values:
            continue
        where = f"{source}, line {reader.line_num}"
        if len(values) != len(names):
            raise ValueError(f"{where}: wrong number of columns")
        records.append((where, *(values[i].strip() for i in indexes), chosen["output"] is None,                        {k: values[i].strip() for k, i in extras.items()}))
    return records


class Records(list):
    pass


class Ledger(dict):
    """Preserve legacy quantity/rate/output tuples with provenance alongside."""
    def __init__(self):
        super().__init__()
        self.info = {}
        self.notes = []
        self.errors = []
        self.mapping = {}
        self.source = None


def classify(groups, categories=None, mapper=None, strict=False):
    known = ALIASES.copy()
    for name, target in (categories or {}).items():
        if norm(target) not in BUCKETS:
            raise ValueError(f"Map {name!r} to one of {', '.join(BUCKETS)}")
        known[norm(name)] = norm(target)
    unknown = {}
    for records in groups:
        for _, cat, *_ in records:
            if norm(cat) not in known:
                unknown.setdefault(norm(cat), cat or "(blank)")
    if unknown:
        if not mapper:
            raise ValueError("Provide --map name=bucket for " + ", ".join(unknown.values()))
        choices = mapper(unknown)
        if any(choices.get(k) not in BUCKETS for k in unknown):
            raise ValueError("Choose a bucket for each category")
        known.update(choices)
    shared = set.intersection(*(r.dimensions for r in groups))
    return [convert(records, known, shared, strict) for records in groups]


def convert(records, known, shared, strict):
    data = Ledger()
    data.columns = records.columns
    data.dimensions = records.dimensions
    data.shared = shared
    outputs = {}
    for where, raw, item, qty, rate, output, inferred, extra in records:
        bucket = known[norm(raw)]
        data.mapping[raw] = bucket
        dims = {k: extra[k] for k in sorted(records.dimensions)}
        key = (bucket, item) + tuple((k, dims[k]) for k in sorted(shared))
        if not item.isprintable() or len(item) > 100 or key in data:
            raise ValueError(f"{where}: invalid or duplicate item in this slice: {item!r}")
        fx = extra.get("fx rate", "")
        if bucket == "sales":
            output = "0"
        elif inferred:
            output = ""
        if not all(re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,8})?", x)
                   for x in (qty, rate, output or "0", fx or "1")):
            raise ValueError(f"{where}: expected nonnegative decimal inputs")
        if fx and not Fraction(fx):
            raise ValueError(f"{where}: FX rate must be positive")
        out = Fraction(output) if output else None
        if out is not None:
            outputs.setdefault(bucket, set()).add(out)
        data[key] = Fraction(qty), Fraction(rate), out
        data.info[key] = dict(dims=dims, fx=Fraction(fx) if fx else None,
                              currency=extra.get("currency", "").upper(), raw=raw, line=where)
    sales = sum((v[0] for k, v in data.items() if k[0]=="sales"), Fraction())
    for key, (q, price, out) in data.items():
        inconsistent = len(outputs.get(key[0], ())) > 1
        if out is None or inconsistent:
            reason = "inconsistent" if inconsistent else "missing"
            issue = f"{data.info[key]['line']} ({key[0]}, {key[1]}): {reason} output"
            data.errors.append(issue)
            data.notes.append(f"{issue}. Used file sales quantity {sales}.")
            data[key] = q, price, sales
    if strict and data.errors:
        raise ValueError(data.errors[0])
    return data


def read_rows(lines, *, categories=None, columns=None, strict=False):
    return classify([parse(lines, "CSV", columns)], categories, strict=strict)[0]


def load_pair(budget, actual, *, categories=None, budget_columns=None, actual_columns=None,
              column_mapper=None, category_mapper=None, strict=False, demo=False):
    groups, sources = [], []
    for role, path, columns in (("Budget", budget, budget_columns),
                                ("Actual", actual, actual_columns)):
        name = "demo-" + role.lower() + ".csv" if demo else Path(path).name
        source = f"{role} - {name}"
        try:
            raw = path.encode("utf-8") if demo else Path(path).read_bytes()
            sources.append((name, hashlib.sha256(raw).hexdigest()))
            groups.append(parse(io.StringIO(raw.decode("utf-8-sig"), newline=""),
                                source, columns, column_mapper))
        except (csv.Error, UnicodeError) as exc:
            raise ValueError(f"{source}: {exc}") from exc
    if not any(groups):
        raise ValueError("Both files contain no data rows")
    ledgers = classify(groups, categories, category_mapper, strict)
    for ledger, source in zip(ledgers, sources):
        ledger.source = source
    return ledgers


def options(pairs):
    values = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not value.strip():
            raise ValueError(f"Expected name=value, got {pair!r}")
        values[key.strip()] = value.strip()
    return values

