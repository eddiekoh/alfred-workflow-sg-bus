#!/usr/bin/env python3
"""Refresh the bundled stop data from SG Bus Data."""
from pathlib import Path
import json
from urllib.request import urlopen

URL = "https://raw.githubusercontent.com/cheeaun/sgbusdata/main/data/v1/stops.min.json"
with urlopen(URL, timeout=30) as response:
    data = json.load(response)
if not isinstance(data, dict) or len(data) < 4000 or not all(
    len(k) == 5 and k.isdigit() and isinstance(v, list) and len(v) == 4 for k, v in data.items()
):
    raise SystemExit("Unexpected stop data format")
destination = Path(__file__).resolve().parent / "Workflow/stops.json"
destination.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
print(f"Updated {len(data)} stops")
