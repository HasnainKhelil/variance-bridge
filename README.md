![variance-bridge | Roastery profit rises from 13,600 to 15,670](https://raw.githubusercontent.com/HasnainKhelil/variance-bridge/main/bridge.svg)

# variance-bridge

**Explain the gap between budget and actual profit.** Drop two CSVs into the desktop app or run the same analysis from Python and the CLI. Your data stays on your computer.

[![Maintenance](https://github.com/HasnainKhelil/variance-bridge/actions/workflows/maintenance.yml/badge.svg)](https://github.com/HasnainKhelil/variance-bridge/actions/workflows/maintenance.yml)
[![PyPI version](https://img.shields.io/pypi/v/variance-bridge)](https://pypi.org/project/variance-bridge/)
[![Downloads per month](https://img.shields.io/pypi/dm/variance-bridge)](https://pypistats.org/packages/variance-bridge)

[Worked examples](USE_CASES.md) · [Report a bug](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=bug.yml) · [Share your experience](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=use_case.yml) · [Verify download counts](MAINTENANCE.md)

## Windows desktop

**[Download the Windows x64 installer](https://github.com/HasnainKhelil/variance-bridge/releases/download/v0.4.1/VarianceBridge-Setup-0.4.1.exe)** · [Release and checksum](https://github.com/HasnainKhelil/variance-bridge/releases/tag/v0.4.1)

Run the per-user installer to create Start menu and desktop shortcuts. Python is bundled. The installer is unsigned. Check its SHA-256 against the release before running it.

1. Open **Variance Bridge** to explore the roastery demo. Hover over a bar for running profit. Click it to rank items by impact.
2. Drop one CSV on **Budget** and the other on **Actual**, or click to browse. The dashboard recalculates when both inputs are valid.
3. Switch between light and dark mode. Export the full analysis to Excel or Markdown, or save a PDF with review notes and source hashes.

### Install with Python

```sh
python -m pip install --upgrade variance-bridge
variance-bridge-gui
```

The desktop command needs a graphical session and Tk. Some Linux distributions package Tk separately as python3-tk. The CLI works without a display.

[Read the sample report](https://github.com/HasnainKhelil/variance-bridge/blob/main/bridge.md) · [Download the workbook](https://github.com/HasnainKhelil/variance-bridge/raw/main/bridge.xlsx) · [Budget](https://github.com/HasnainKhelil/variance-bridge/blob/main/budget.csv) · [Actual](https://github.com/HasnainKhelil/variance-bridge/blob/main/actual.csv)

## Try it with a coffee roastery

Use Python 3.10+ in a virtual environment.

```sh
python -m pip install variance-bridge
variance-bridge --demo -o roastery
```

Open `roastery/bridge.xlsx`. **Why did profit beat plan by 2,070 when prices worked against us?** In Item detail, filter to sales. Customers bought 50% Reserve instead of the planned 40%. That shift added 1,100 at standard prices. The cheaper bean mix added another 90, but using 50 extra kilos cost 270.

### Try a subscription business

Revenue rises and profit improves by 426, yet margin falls. [Reproduce the case](USE_CASES.md#2-how-much-of-subscription-growth-came-from-currency-and-product-changes) with different source headers, two regions, a product launch, a discontinued product and EUR to USD conversion. The walkthrough shows how to check each effect by hand.

## Run a close

```sh
variance-bridge budget.csv actual.csv -o close-dec
variance-bridge budget.csv actual.csv --json > results.json
```

Standard output defaults to Markdown. Use a new or empty folder for each export. Invalid inputs exit with code 2. JSON includes `summary` and `rows`, with monetary amounts in **integer cents**.

```python
from variance_bridge import analyze, summary, excel

rows = analyze("budget.csv", "actual.csv")
print(summary(rows)["Yield"])  # -27000 cents in the sample
excel(rows, "review.xlsx")
```

### CSV contract

```csv
category,item,quantity,rate,output
sales,Classic,600,20,
material,Arabica,700,6,1000
labor,Roasting,200,20,1000
overhead,Machine,100,10,1000
```

- Headers and categories ignore case and surrounding whitespace. Extra columns are fine. Category also accepts type, bucket, group, class or account type. Item accepts name, account, SKU or description. Quantity accepts qty or units. Rate accepts price, unit_cost or unit_price.
- Drop both files. The column mapper resolves missing fields separately. Category mappings can be remembered until you quit. Use nonnegative decimals. The file must have one row per mapped bucket, item and combination of shared dimensions.
- Missing cost output uses the total sales quantity in that file, including when sales are zero. Conflicting explicit output replaces every output in that bucket with this total. Strict output rejects missing or conflicting values. With zero budget output, allowed input defaults to actual input. Sales ignores output.
- Shared extra headers such as region and channel become matching keys. All extra fields are available as filters. If a field exists on just one side, filtering it excludes rows without that field. Compare periods using the same dimension values, or remove the period column when comparing different periods. Avoid free-form extra fields that change between files.

## Review a flux

Switch between **Profit ($)** and **Margin (%)**. Click a driver and double-click any item to enter commentary, select a classification and assign an owner. Notes stay with their item across slices in the current session. Export before replacing the data or quitting. Excel and PDF capture the entire current slice, including unflagged items. Show Material Only narrows the on-screen queue.

- **Scope changes.** An actual-only line or zero budget amount moves to New / Unbudgeted. The reverse moves to Discontinued / Canceled. These amounts include any translation and are excluded from comparable quantity pools. Matched lines with both amounts zero have no impact.
- **Margin.** Profit covers all inputs supplied. For gross margin supply only revenue and direct costs. Include operating costs for operating margin. Each contribution is (driver profit less budget margin times driver revenue) divided by actual revenue. Cumulative positions are rounded to 0.0001 percentage points to keep the displayed change exact. Zero sales on either side makes the ratio unavailable.
- **Materiality.** Both absolute change and absolute change divided by absolute budget must strictly exceed their respective limits. New and discontinued lines are always flagged. The initial 5,000 and 5% are editable examples. Select Apply to update the queue.
- **Currency.** Optional currency and fx_rate columns use reporting units per local unit. Supply rates for both periods when possible. A rate supplied in just one period applies to both periods of that item. With neither rate, the item is assumed to be in the reporting currency at 1. Each slice can contain at most one such currency code. For example, EUR and JPY rows without rates are rejected even if a USD row has a rate of 1. Constant Currency separates signed actual local value times the rate change. Turning it off includes FX in Price. The FX bar is hidden when the current slice has no rates.
- **Evidence.** Audit & Metadata records hashes of the bytes read, timestamps, import decisions, filters, thresholds and both tie-outs. This is a run snapshot. It does not provide approval controls, independent validation of inputs or tamper-proof edit history.

~~~sh
variance-bridge budget.csv actual.csv --absolute 5000 --percent 5 --slice region=East -o east
~~~

Repeat --slice to combine dimensions. Add --strict-output for mandatory consistent cost output or --reported to include FX in Price. JSON margin_micro values are millionths of a ratio. Excel and PDF include both views. Markdown is the monetary bridge.

### Custom imports in scripts

~~~sh
variance-bridge plan.csv results.csv --map "Freight=overhead" --budget-column "item=Product ID" --actual-column "rate=Tariff"
~~~

In Python use the same mappings with analyze():

~~~python
from variance_bridge import analyze
rows = analyze("plan.csv", "results.csv", categories={"Freight":"overhead"},
               budget_columns={"item":"Product ID"}, actual_columns={"rate":"Tariff"})
~~~

See [the full alias list](https://github.com/HasnainKhelil/variance-bridge/blob/main/variance_import.py) for automatic mappings.

## Check the math

Revenue adds to profit and costs reduce it. Positive changes are favorable. Profit here covers only the supplied lines.

| Driver | How the calculation works |
| --- | --- |
| Price | Actual quantity times the change in selling price or input rate, reversing the sign for costs |
| Volume | Sales unit growth at budget mix and prices, less the standard cost of production growth |
| Mix | Actual quantity less the actual pool total allocated in budget proportions, valued at signed standard rates for sales and materials |
| Yield | Standard material allowed for actual output less actual total material at budget mix, valued at standard cost |
| Efficiency | Allowed hours or overhead driver units less actual usage, times the standard rate |

Allowed input equals budget input times actual output divided by budget output. Material mix and yield together explain usage. Adding a second material efficiency line would count it twice.

The engine uses exact fractions. Each item benchmark is rounded to cents with ties to even before taking differences. This keeps **budget + all active drivers = actual** even for repeating mix ratios. The workbook is a snapshot. Edit the CSVs and rerun to update it.

## Contributing

[Start with a small contribution](CONTRIBUTING.md) or [suggest an improvement](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=feature.yml). A synthetic CSV pair and an independent calculation make a useful regression test. Keep real financial records out of public threads.

For vulnerabilities, [report privately](https://github.com/HasnainKhelil/variance-bridge/security/advisories/new). See [security and data handling](SECURITY.md) for safe reporting and installer checks.

[Maintenance and download methodology](MAINTENANCE.md) · [MIT license](https://github.com/HasnainKhelil/variance-bridge/blob/main/LICENSE)
