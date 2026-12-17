"""CSV resolution shared by the desktop, CLI and Python library."""
import csv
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
    records = []
    for values in reader:
        if not values:
            continue
        where = f"{source}, line {reader.line_num}"
        if len(values) != len(names):
            raise ValueError(f"{where}: wrong number of columns")
        records.append((where, *(values[i].strip() for i in indexes), chosen["output"] is None))
    return records


def classify(groups, categories=None, mapper=None):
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
    return [convert(records, known) for records in groups]


def convert(records, known):
    data, outputs = {}, {}
    for where, raw, item, qty, rate, output, inferred in records:
        bucket = known[norm(raw)]
        if not item.isprintable() or len(item) > 100 or (bucket, item) in data:
            raise ValueError(f"{where}: invalid or duplicate item in {bucket}: {item!r}")
        if bucket == "sales":
            output = "0"
        elif not output:
            output, inferred = qty, True
        if not all(re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,8})?", x)
                   for x in (qty, rate, output)):
            raise ValueError(f"{where}: expected nonnegative decimal inputs")
        out = Fraction(output)
        if not inferred and outputs.setdefault(bucket, out) != out:
            raise ValueError(f"{where}: inconsistent explicit output within {bucket}")
        data[bucket, item] = Fraction(qty), Fraction(rate), out
    return data


def read_rows(lines, *, categories=None, columns=None):
    return classify([parse(lines, "CSV", columns)], categories)[0]


def load_pair(budget, actual, *, categories=None, budget_columns=None, actual_columns=None,
              column_mapper=None, category_mapper=None):
    groups = []
    for role, path, columns in (("Budget", budget, budget_columns),
                                ("Actual", actual, actual_columns)):
        source = f"{role} - {Path(path).name}"
        try:
            with open(path, encoding="utf-8-sig", newline="") as stream:
                groups.append(parse(stream, source, columns, column_mapper))
        except (csv.Error, UnicodeError) as exc:
            raise ValueError(f"{source}: {exc}") from exc
    if not any(groups):
        raise ValueError("Both files contain no data rows")
    return classify(groups, categories, category_mapper)


def options(pairs):
    values = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not value.strip():
            raise ValueError(f"Expected name=value, got {pair!r}")
        values[key.strip()] = value.strip()
    return values
