![variance-bridge | Roastery profit rises from 13,600 to 15,670](https://raw.githubusercontent.com/HasnainKhelil/variance-bridge/main/bridge.svg)

# variance-bridge

**Explain the gap between budget and actual profit.** Drop two CSVs into the desktop app or run the same analysis from Python and the CLI. Your data stays on your computer.

## Windows desktop

**[Download the Windows x64 installer](https://github.com/HasnainKhelil/variance-bridge/releases/download/v0.3.0/VarianceBridge-Setup-0.3.0.exe)** · [Release and checksum](https://github.com/HasnainKhelil/variance-bridge/releases/tag/v0.3.0)

Run the per-user installer to create Start menu and desktop shortcuts. Python is bundled. The installer is unsigned. Check its SHA-256 against the release before running it.

1. Open **Variance Bridge** to explore the roastery demo. Hover over a bar for running profit. Click it to rank items by impact.
2. Drop one CSV on **Budget** and the other on **Actual**, or click to browse. The dashboard recalculates when both inputs are valid.
3. Switch between light and dark mode. Export the full analysis to Excel or Markdown, or save a one-page PDF summary.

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
- Drop both files. Column Mapper resolves missing or ambiguous fields separately for each file. Category Mapping asks once for each new label across the pair. Remembered choices last until you quit. Sales ignores output. Missing or blank cost output uses that row's quantity, so use explicit production totals to measure production efficiency.
- Match by mapped bucket and trimmed, case-sensitive item. Keep each pair unique. A missing side has zero quantity, rate and output. An actual-only line therefore contributes its entire signed amount to Price. Include a zero-quantity budget row with a standard rate to attribute it differently.
- If budget pool quantity is zero, use actual quantities for the revised mix. With zero budget output, use actual input as the allowed quantity. All lines still reconcile in cents. A header-only file can represent one empty side.
- Use nonnegative decimal values, one currency and comparable units within each pool. Repeat the same explicit production output across each cost bucket. Fixed overhead absorption and inventory timing are outside this model.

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

The engine uses exact fractions. Each item benchmark is rounded to cents with ties to even before taking differences. This keeps **budget + five effects = actual** even for repeating mix ratios. The workbook is a snapshot. Edit the CSVs and rerun to update it.

## Contributing

Install from a checkout with `python -m pip install -e .` and run `python -m unittest -v`. Include a small synthetic CSV pair and hand-calculated expected effects for changes to the model. Keep real company data out of issues and pull requests.

[MIT license](https://github.com/HasnainKhelil/variance-bridge/blob/main/LICENSE)

