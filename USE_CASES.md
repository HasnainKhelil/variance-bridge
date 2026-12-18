# Three questions to ask at close

These are **synthetic, reproducible examples**. They describe decisions an analyst can make with the tool. No customer, employer or external adoption is implied.

Run the commands from the repository root after [installation](README.md#install-with-python). In the desktop app, open the same CSV pairs using Budget and Actual. All amounts below are in reporting currency units. The CLI JSON stores amounts in cents.

## 1. Did a better sales mix offset higher production costs?

A roastery sells more Reserve than planned. Use [budget.csv](budget.csv) and [actual.csv](actual.csv) to separate the change in product mix from the cost of consuming extra beans.

~~~sh
variance-bridge budget.csv actual.csv --strict-output -o coffee-review
~~~

Review **Profit bridge** first. Starting from 13,600, subtract 60 for price, add 1,360 for volume and 1,190 for mix, then subtract 270 for yield and 150 for efficiency. The result is **15,670**, up 2,070.

In **Item detail**, split the 1,190 mix benefit into 1,100 from sales and 90 from materials. The extra 50 kilos cost 270 at the budget blend rate of 5.40. Ask production why usage increased before concluding the cheaper blend saved money.

## 2. How much of subscription growth came from currency and product changes?

Use the [subscription budget](examples/subscriptions-budget.csv) and [actuals](examples/subscriptions-actual.csv). The source files use different headers and aliases. Rates are USD per EUR. Compute serves only the Core product, so its explicit output is the number of Core subscriptions.

~~~sh
variance-bridge examples/subscriptions-budget.csv examples/subscriptions-actual.csv --strict-output -o subscription-review
~~~

| Effect | USD | Independent calculation |
| --- | ---: | --- |
| Budget | 1,650 | (100 × 20 + 20 × 15 − 100 × 8) × 1.10 |
| Price | +121 | 110 × (2 − 1) × 1.10 |
| Volume | +132 | 10 × (20 − 8) × 1.10 |
| New Add-on | +360 | 10 × 30 × 1.20 |
| Discontinued Legacy | −330 | −20 × 15 × 1.10 |
| FX on comparable lines | +143 | 110 × (22 − 9) × (1.20 − 1.10) |
| Actual | **2,076** | (110 × 22 + 10 × 30 − 110 × 9) × 1.20 |

Mix, yield and efficiency are zero. Of the 426 improvement, 253 came from comparable price and volume, 30 from product changes and 143 from FX. Switch to **Margin (%)**. Revenue grew faster than profit and margin moved from 65.2174% to 63.6029%. Re-run with `--reported` to see Price change to 264 while profit stays at 2,076.

## 3. Which East region lines require a written explanation?

~~~sh
variance-bridge examples/subscriptions-budget.csv examples/subscriptions-actual.csv --slice region=East --absolute 308 --percent 10 --json
~~~

Profit moves from 1,320 to 1,716. Core sales rose 704 (32%) and should be flagged. Compute cost rose 308 (35%). Its absolute change equals the threshold, so it stays below the cutoff. On the desktop, apply the same thresholds and use **Show Material Only** to see Core. Export the workbook and check that both East lines remain available for review. On the full dataset, both West product changes are always flagged.

## Share what happened in your own workflow

[Share a first-hand use case](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=use_case.yml) after you have tried the tool. A short description of the decision and one limitation is useful. Use synthetic numbers. Reports are public, and maintainers should ask permission before quoting or naming a user.

[Report a reproducible problem](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=bug.yml) · [Security concerns](SECURITY.md) · [Executable checks](test_use_cases.py)
