"""Read a saved PyPI Stats response or collect a fresh public daily series once."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://pypistats.org/api/packages/variance-bridge/overall?mirrors=false"


def summary(raw: bytes) -> str:
    response = json.loads(raw)
    if (response["package"] != "variance-bridge"
            or response["type"] != "overall_downloads"):
        raise ValueError("Unexpected PyPI Stats payload")
    series = {}
    for item in response["data"]:
        day = date.fromisoformat(item["date"])
        count = item["downloads"]
        if (item["category"] != "without_mirrors" or day in series
                or type(count) is not int or count < 0):
            raise ValueError("Invalid or duplicate daily record")
        series[day] = count
    if not series:
        raise ValueError("No data available")
    days = sorted(series)[-7:]
    lines = [
        "## Variance Bridge downloads",
        "",
        f"[PyPI Stats daily series]({SOURCE}) · known mirrors excluded",
        "",
        "| Date | Downloads |",
        "| --- | ---: |",
        *(f"| {day} | {series[day]:,} |" for day in reversed(days)),
        "",
        "Latest available dates only. Missing dates are unknown. "
        "Downloads can include CI, automated jobs and repeated installs. "
        "They do not identify unique people, installations or organizations.",
        "",
        f"Response SHA-256 (local copy)  `{hashlib.sha256(raw).hexdigest()}`",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--read", type=Path, help="replay an existing JSON snapshot offline")
    choice.add_argument("--save", type=Path, help="save fresh data to a new JSON file")
    args = parser.parse_args()
    if args.read:
        print(summary(args.read.read_bytes()))
        return
    if args.save.exists():
        parser.error("choose a new snapshot path or replay the existing file with --read")
    request = Request(SOURCE, headers={"User-Agent": "variance-bridge-maintenance/1"})
    with urlopen(request, timeout=20) as response:
        raw = response.read(2_000_000)
    report = summary(raw)
    with args.save.open("xb") as handle:
        handle.write(raw)
    print(report)
    print("\nRetrieved UTC", datetime.now(timezone.utc).isoformat())


if __name__ == "__main__":
    main()
