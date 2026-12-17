"""A signed budget-to-actual profit bridge. All calculations use exact ratios."""
import argparse
import re
import json
from pathlib import Path
from variance_import import read_rows, options
from variance_flux import analyze, bridge, summary, money, drivers, DRIVERS, BASE
from variance_reports import excel, pdf

COLUMNS = ("Category","Item","Budget",*BASE,"Actual")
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


def markdown(rows):
    s = summary(rows)
    columns = ("Category","Item","Budget",*drivers(rows),"Actual")
    balance = s["Budget"]
    lines = ["# Budget to actual", "",
             f"**{money(balance)} → {money(s['Actual'])}**  ·  Net change **{money(s['Actual']-balance)}**",
             "", "Positive effects improve profit. Costs appear as negative amounts.", "",
             "| Driver | Impact | Direction | Running profit |", "|---|---:|---|---:|"]
    for k in drivers(rows):
        v = s[k]
        balance += v
        direction = "Favorable" if v > 0 else "Adverse" if v else "Flat"
        lines.append(f"| {k} | {money(v)} | {direction} | {money(balance)} |")
    lines += ["", "## Item detail", "", "| " + " | ".join(columns) + " |",
              "|---|---|" + "---:|" * (len(columns)-2)]
    for row in rows:
        item = re.sub(r"([^\w ])", r"\\\1", row["Item"])
        lines.append("| " + " | ".join([row["Category"], item] +
                     [money(row[k]) for k in columns[2:]]) + " |")
    return "\n".join(lines) + "\n"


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
    parser.add_argument("--strict-output",action="store_true")
    parser.add_argument("--reported",action="store_true",help="include FX in price")
    parser.add_argument("--absolute",default="5000")
    parser.add_argument("--percent",default="5")
    parser.add_argument("--slice",action="append",default=[],metavar="dimension=value")
    args = parser.parse_args()
    if (args.demo and args.budget) or (not args.demo and not args.actual):
        parser.error("provide budget.csv actual.csv or --demo")
    try:
        paths = DEMO if args.demo else (args.budget,args.actual)
        rows = analyze(*paths,demo=args.demo,strict=args.strict_output,constant=not args.reported,
                       absolute=args.absolute,percent=args.percent,filters=options(args.slice),
                       categories=options(args.map),budget_columns=options(args.budget_column),
                       actual_columns=options(args.actual_column))
        if not rows:
            parser.error("No items in this slice")
        report = markdown(rows)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            if any(args.out.iterdir()):
                parser.error("choose an empty output folder")
            pdf(rows, args.out / "bridge.pdf")
            excel(rows, args.out / "bridge.xlsx")
            (args.out / "bridge.md").write_text(report, encoding="utf-8")
        print(json.dumps({"summary": summary(rows), "rows": rows, "margin_micro": rows.margin,
                          "audit": list(rows.audit()), "flagged": [d["flag"] for d in rows.details]}) if args.json else
              report.replace("→", "->").replace("·", "|"), end="\n" if args.json else "")
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
