# Maintenance and download evidence

[Maintenance runs](https://github.com/HasnainKhelil/variance-bridge/actions/workflows/maintenance.yml) · [Releases](https://github.com/HasnainKhelil/variance-bridge/releases) · [Issues](https://github.com/HasnainKhelil/variance-bridge/issues) · [Pull requests](https://github.com/HasnainKhelil/variance-bridge/pulls)

## Check the download data

[PyPI Stats](https://pypistats.org/packages/variance-bridge) reported **401 downloads on 2026-12-17** for variance-bridge, excluding known mirrors. The daily API response available on December 18 had just one row. Daily, weekly and monthly totals overlapped. Do not add them together.

[Daily source](https://pypistats.org/api/packages/variance-bridge/overall?mirrors=false) · [Saved baseline](examples/pypistats-2026-12-17.json) · [API documentation](https://pypistats.org/api/) · [How to interpret counts](https://packaging.python.org/en/latest/guides/analyzing-pypi-package-downloads/)

From the repository root, replay the baseline with Python 3.10+ and no network access.

~~~sh
python examples/download_stats.py --read examples/pypistats-2026-12-17.json
~~~

To independently check the current series, run the next command once, then reuse the saved response. The service updates daily. Use a fresh filename on a later day. The summary shows up to seven available dates. The full JSON includes the available historical window.

~~~sh
python examples/download_stats.py --save downloads.json
python examples/download_stats.py --read downloads.json
~~~

Compare the package name, category, date and count. The SHA-256 is for checking your local copy. Whitespace differences, new days and revisions can change the hash. PyPI Stats is a third-party aggregation of public package downloads. Automated jobs, caches, repeated downloads and mirrors affect the count. It cannot establish a user count, independent deployments, endorsements or Windows installer usage. No application telemetry is collected by this workflow.

## Automated checks

The [workflow](.github/workflows/maintenance.yml) runs on pushes and pull requests to main, on manual dispatch and on Mondays at 03:23 UTC. It installs this checkout, tests Python 3.10 and 3.13 on Linux and 3.12 on Windows, runs the desktop tests on Windows and smoke-tests installed CLI exports outside the checkout. It has read-only repository permissions. It does not publish releases or create commits, comments or issues.

Only the scheduled run requests the daily download series. Open the run summary and the **pypistats** artifact to compare the dated records. Artifacts request 90 days of retention, subject to repository policy. A failed data request is reported as unavailable. Do not replace it with zero. Do not sum overlapping snapshots.

## Maintainer review

A workflow run only shows what automation checked. Maintain a record of substantive work through the relevant issue, pull request, test or release note.

1. Review failures on each supported platform. Reproduce with the smallest synthetic input and determine whether the issue is in the project, a dependency or runner setup.
2. Read new reports and proposals. Keep private security discussions out of public threads. Ask for a synthetic case if a calculation is unclear.
3. Check pending changes against the [contribution guide](CONTRIBUTING.md). Review signs, rounding, scope changes, audit metadata and compatibility. Review dependency notices and verify any needed updates.
4. For real changes, link the regression test, explain the resolution and document the released version. If nothing needs changing, no commit is necessary.
5. Keep first-hand reports separate from demos. Ask permission before naming a user or quoting them. Disclose who performed each review and distinguish automated checks from maintainer decisions.
