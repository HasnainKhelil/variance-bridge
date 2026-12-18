# Contributing to Variance Bridge

An independent calculation, a smaller failing CSV or a clarification to an example can be as useful as code. Contributions are welcome from analysts, students and developers.

## Choose a starting point

- [Try one of the examples](USE_CASES.md). Compare a driver with your own arithmetic and show your work if it differs.
- [Search issues](https://github.com/HasnainKhelil/variance-bridge/issues) and [open pull requests](https://github.com/HasnainKhelil/variance-bridge/pulls) before starting a change.
- [Report a problem](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=bug.yml) with a minimal pair of invented CSVs. [Propose an improvement](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=feature.yml) with a decision it would support. [Describe a real use](https://github.com/HasnainKhelil/variance-bridge/issues/new?template=use_case.yml) in your own words.
- For a possible security problem follow [SECURITY.md](SECURITY.md). Keep details out of public issues and Actions logs.

## Reproduce from a clean checkout

Fork the repository, clone your fork and create a short-lived branch. Use Python 3.10 or later. Tk is required for desktop tests. On some Linux distributions install the matching python3-tk package.

~~~sh
git clone https://github.com/YOUR-USERNAME/variance-bridge.git
cd variance-bridge
git switch -c fix/describe-the-problem
python -m venv .venv
~~~

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then run from the repository root.

~~~sh
python -m pip install -e .
python -m unittest discover -v
variance-bridge --demo --json
~~~

Display tests skip unless explicitly enabled. On Windows PowerShell with an interactive desktop, run the following. Remove the variable afterwards to return to the headless suite.

~~~powershell
$env:VB_UI_TEST = '1'
python -m unittest discover -v
Remove-Item Env:VB_UI_TEST
~~~

## Locate the change

| Area | Implementation | Focused test |
| --- | --- | --- |
| Headers, category aliases, validation | variance_import.py | python -m unittest test_import |
| Exact amounts, FX, scope, filters, margin, thresholds | variance_flux.py | python -m unittest test_flux |
| CLI, Markdown and demo | variance_bridge.py | python -m unittest test_bridge |
| Desktop interaction and workbook/PDF output | variance_desktop.py, variance_reports.py | python -m unittest test_desktop test_flux |
| Published examples | USE_CASES.md, examples/ | python -m unittest test_use_cases |

## What a useful regression looks like

Start with a failing test. Remove unrelated rows and columns while preserving the failure. Keep all figures synthetic and explain the expected result independently. For example, an item that changes by exactly 308 should be unflagged at a 308 absolute cutoff, even if its percentage change crosses the other threshold.

- Keep the signed-cents identity exact on every row and across the bridge. Costs reduce profit. Preserve ties-to-even rounding. Use exact arithmetic for money.
- For scope and FX changes, test both the default and reported views. Confirm both lead to the same actual total. Include zero-sales behavior for changes to margin.
- For import changes, test the unambiguous case, ambiguous headers and a rejected case. Check source notes and hashes. Include the dimension keys if slicing matters.
- For exports, confirm untrusted text remains literal, check worksheet names and open the artifact in a reader. Include a synthetic screenshot only if helpful. For UI changes check dark and light mode, cancellation and the demo.

## Submit and review

Commit the smallest cohesive change, push the branch to your fork and open a pull request against main. Describe the reason, before/after behavior, commands run and any untested platform. Include regression tests and update examples for intentional behavior changes. Keep unrelated formatting, generated reports, local environments, binaries, company files and credentials out of the diff.

Maintainers should reproduce the issue, verify the arithmetic and data handling, inspect CI and explain decisions. Credit independent contributors accurately. Link the fix to its report and name the first released version containing it when available. Only maintainers run release workflows. Submit work you have the right to contribute under the [MIT license](LICENSE).
