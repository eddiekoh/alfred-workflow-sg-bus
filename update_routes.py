#!/usr/bin/env python3
"""Refresh the bundled stop-to-service mapping from SG Bus Data."""
import json
from pathlib import Path
from urllib.request import urlopen

URL = "https://data.busrouter.sg/v1/raw/bus-routes.datamall.json"


def main():
    with urlopen(URL, timeout=60) as response:
        rows = json.load(response)
    routes = {}
    for row in rows:
        code = str(row.get("BusStopCode", ""))
        number = str(row.get("ServiceNo", "")).strip()
        if len(code) == 5 and code.isdigit() and number:
            routes.setdefault(code, set()).add(number)
    if len(routes) < 4000:
        raise SystemExit("Unexpected route data")
    data = {code: sorted(numbers) for code, numbers in sorted(routes.items())}
    destination = Path(__file__).resolve().parent / "Workflow/routes.json"
    destination.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"Updated routes for {len(data)} stops")


if __name__ == "__main__":
    main()
