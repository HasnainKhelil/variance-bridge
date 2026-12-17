"""A signed budget-to-actual profit bridge. All calculations use exact ratios."""
import argparse
import re
import json
from variance_import import load_pair, read_rows, options
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

DRIVERS = ("Price", "Volume", "Mix", "Yield", "Efficiency")
COLUMNS = ("Category", "Item", "Budget", *DRIVERS, "Actual")
DEMO = ("""category,item,quantity,rate,output
sales,Classic,600,20,
sales,Reserve,400,30,
material,Arabica,700,6,1000
material,Robusta,300,4,1000
labor,Roasting,200,20,1000
overhead,Machine,100,10,1000""",
"""category,item,quantity,rate,output
sales,Classic,550,21,
sales,Reserve,550,30,
material,Arabica,760,6.5,1100
material,Robusta,390,4,1100
labor,Roasting,230,21,1100
overhead,Machine,105,10,1100""")


def bridge(budget, actual):
    """Return dictionaries of signed integer cents, one per item."""
    zero = (Fraction(0),) * 3
    keys = dict.fromkeys((*budget, *actual))
    totals = defaultdict(Fraction)
    for side, data in enumerate((budget, actual)):
        for (category, _), (qty, _, _) in data.items():
            totals[side, category] += qty

    rows = []
    for key in keys:
        q, p, output = budget.get(key, zero)
        category, item = key
        a, rate, made = actual.get(key, zero)
        sales = category == "sales"
        sign = 1 if sales else -1
        if category in ("sales", "material"):
            pool = totals[0, category]
            revised = q * totals[1, category] / pool if pool else a
        # Without a baseline, use actual input instead of inventing a ratio.
        allowed = revised if sales else (q * made / output if output else a)
        # Round cumulative benchmark amounts so adjacent differences telescope.
        def standard(units):
            return round(sign * units * p * 100)

        start, flex, used = map(standard, (q, allowed, a))
        end = round(sign * a * rate * 100)
        mix = yield_effect = efficiency = 0
        if sales:
            mix = used - flex
        elif category == "material":
            mix = used - standard(revised)
            yield_effect = standard(revised) - flex
        else:
            efficiency = used - flex
        values = (category, item, start, end - used, flex - start,
                  mix, yield_effect, efficiency, end)
        rows.append(dict(zip(COLUMNS, values)))
    return rows


def analyze(budget, actual, **mapping):
    """Return signed cents. Supply categories, budget_columns or actual_columns as dicts."""
    return bridge(*load_pair(budget, actual, **mapping))


def summary(rows):
    return {k: sum(row[k] for row in rows) for k in COLUMNS[2:]}


def money(n):
    return f"{'-' if n < 0 else ''}{abs(n)//100:,}.{abs(n)%100:02d}"


def markdown(rows):
    s = summary(rows)
    balance = s["Budget"]
    lines = ["# Budget to actual", "",
             f"**{money(balance)} → {money(s['Actual'])}**  ·  Net change **{money(s['Actual']-balance)}**",
             "", "Positive effects improve profit. Costs appear as negative amounts.", "",
             "| Driver | Impact | Direction | Running profit |", "|---|---:|---|---:|"]
    for k in DRIVERS:
        v = s[k]
        balance += v
        direction = "Favorable" if v > 0 else "Adverse" if v else "Flat"
        lines.append(f"| {k} | {money(v)} | {direction} | {money(balance)} |")
    lines += ["", "## Item detail", "", "| " + " | ".join(COLUMNS) + " |",
              "|---|---|" + "---:|" * 7]
    for row in rows:
        item = re.sub(r"([^\w ])", r"\\\1", row["Item"])
        lines.append("| " + " | ".join([row["Category"], item] +
                     [money(row[k]) for k in COLUMNS[2:]]) + " |")
    return "\n".join(lines) + "\n"


def excel(rows, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    from openpyxl.formatting.rule import DataBarRule

    book = Workbook()
    sheet = book.active
    sheet.title = "Profit bridge"
    detail = book.create_sheet("Item detail")
    s = summary(rows)
    balance = s["Budget"]
    sheet.append(["VARIANCE BRIDGE", "IMPACT", "DIRECTION", "RUNNING PROFIT"])
    sheet.append(["Budget", None, None, balance / 100])
    for k in DRIVERS:
        v = s[k]
        balance += v
        sheet.append([k, v / 100, "Favorable" if v > 0 else "Adverse" if v else "Flat",
                      balance / 100])
    sheet.append(["Actual", (balance - s["Budget"]) / 100, "Net change", balance / 100])
    sheet.conditional_formatting.add("B3:B7", DataBarRule(
        start_type="min", end_type="max", color="8CDCD0"))
    detail.append(COLUMNS)
    for r in rows:
        detail.append([r["Category"], r["Item"]] + [r[k]/100 for k in COLUMNS[2:]])
        detail.cell(detail.max_row, 2).data_type = "s"
    detail.auto_filter.ref = detail.dimensions
    for tab in book:
        tab.sheet_view.showGridLines = False
        tab.freeze_panes = "B2" if tab == sheet else "C2"
        tab.sheet_properties.tabColor = "0C9382"
        for i in range(1, tab.max_column + 1):
            tab.column_dimensions[get_column_letter(i)].width = 26 if i <= 2 else 21
        for i, line in enumerate(tab.rows, 1):
            tab.row_dimensions[i].height = 32 if tab == sheet else 23
            dark = i == 1 or (tab == sheet and i == 8)
            bg = "112C40" if dark else ("EDF7F6" if i % 2 == 0 else "FFFFFF")
            for cell in line:
                color = "FFFFFF" if dark else "17354A"
                if not dark and isinstance(cell.value, (int, float)) and (
                    (tab == sheet and cell.column == 2) or
                    (tab == detail and 4 <= cell.column <= 8)
                ):
                    color = "087461" if cell.value > 0 else "B33835" if cell.value else "718290"
                cell.font = Font(name="Calibri", size=11, bold=dark, color=color)
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.alignment = Alignment(vertical="center", indent=1,
                    horizontal="right" if cell.data_type == "n" else "left")
                cell.number_format = '#,##0.00;(#,##0.00);"-"'
    book.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("budget", nargs="?")
    parser.add_argument("actual", nargs="?")
    parser.add_argument("--demo", action="store_true", help="run the coffee roastery example")
    parser.add_argument("-o", "--out", type=Path, help="new or empty report folder")
    parser.add_argument("--json", action="store_true", help="print integer cents as JSON")
    for flag, spec in (("--map", "name=bucket"), ("--budget-column", "field=header"),
                       ("--actual-column", "field=header")):
        parser.add_argument(flag, action="append", default=[], metavar=spec, help="repeat as needed")
    args = parser.parse_args()
    if (args.demo and args.budget) or (not args.demo and not args.actual):
        parser.error("provide budget.csv actual.csv or --demo")
    try:
        rows = (bridge(*(read_rows(x.splitlines()) for x in DEMO)) if args.demo
                else analyze(args.budget, args.actual, categories=options(args.map),
                             budget_columns=options(args.budget_column),
                             actual_columns=options(args.actual_column)))
        report = markdown(rows)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            if any(args.out.iterdir()):
                parser.error("choose an empty output folder")
            excel(rows, args.out / "bridge.xlsx")
            (args.out / "bridge.md").write_text(report, encoding="utf-8")
        print(json.dumps({"summary": summary(rows), "rows": rows}) if args.json else
              report.replace("→", "->").replace("·", "|"), end="\n" if args.json else "")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
