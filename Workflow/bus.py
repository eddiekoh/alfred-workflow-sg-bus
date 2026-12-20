#!/usr/bin/env python3
"""Backend for the SG Bus Alfred UI. Location is used locally for distance only."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
HELPER = ROOT / ".location" / "SG Bus Location.app"


def distance_m(lat, lon, stop_lat, stop_lon):
    a, b = math.radians(lat), math.radians(stop_lat)
    dlat, dlon = b - a, math.radians(stop_lon - lon)
    h = math.sin(dlat / 2)**2 + math.cos(a) * math.cos(b) * math.sin(dlon / 2)**2
    return 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, h))))


@lru_cache(maxsize=1)
def stops():
    return json.loads((ROOT / "stops.json").read_text())


def nearby(lat, lon, data, limit=12, radius=2000):
    found = []
    for code, (x, y, name, road) in data.items():
        dist = distance_m(lat, lon, y, x)
        if dist <= radius:
            found.append((dist, code, name, road))
    return sorted(found)[:limit]


def location():
    with tempfile.TemporaryDirectory(prefix="sg-bus-location-") as tmp:
        output = Path(tmp) / "location.json"
        try:
            subprocess.run(["/usr/bin/open", "-n", "-W", str(HELPER), "--args", str(output)],
                           timeout=100, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            result = json.loads(output.read_text())
        except (OSError, subprocess.SubprocessError, ValueError):
            raise ValueError("Location helper did not respond. Enter a stop code instead.")
        if "error" in result:
            raise ValueError(result["error"])
        return float(result["latitude"]), float(result["longitude"])


def fetch_services(code):
    key = os.environ.get("lta_account_key", "").strip()
    if key:
        url = "https://datamall2.mytransport.sg/ltaodataservice/v3/BusArrival?" + urlencode({"BusStopCode": code})
        headers = {"AccountKey": key, "accept": "application/json"}
    else:
        url = "https://arrivelah2.busrouter.sg/?" + urlencode({"id": code})
        headers = {"accept": "application/json", "User-Agent": "Alfred-SG-Bus/1.0"}
    try:
        with urlopen(Request(url, headers=headers), timeout=10) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise ValueError(f"Arrival service returned HTTP {exc.code}. Check the LTA key or try again.")
    except (URLError, TimeoutError, OSError, ValueError):
        raise ValueError("Arrival service unavailable. Try Refresh.")
    if not isinstance(payload, dict):
        raise ValueError("Unexpected arrival response. Try Refresh.")
    return payload.get("Services" if key else "services") or [], bool(key)


def minutes(value, now):
    if not value:
        return "—"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return "—"
        seconds = (dt - now).total_seconds()
        if seconds < -60:
            return "—"
        return "Arr" if seconds < 60 else f"{int(seconds // 60)} min"
    except (ValueError, TypeError):
        return "—"


def arrival_rows(services, official, now=None):
    now = now or datetime.now(timezone.utc)
    rows = []
    for service in services:
        number = str(service.get("ServiceNo" if official else "no", ""))
        if not number:
            continue
        buses = [service.get(k) or {} for k in (("NextBus", "NextBus2", "NextBus3") if official else ("next", "next2", "next3"))]
        times = [minutes(bus.get("EstimatedArrival" if official else "time"), now) for bus in buses]
        row = {"uid": number, "serviceName.text": number}
        for prefix, bus, time in zip(("first", "second", "third"), buses, times):
            load = bus.get("Load" if official else "load", "")
            kind = bus.get("Type" if official else "type", "")
            load_text = {"SEA": "Seats available", "SDA": "Standing", "LSD": "Limited standing"}.get(load, "—")
            type_text = {"SD": "Single deck", "DD": "Double deck", "BD": "Bendy bus"}.get(kind, "—")
            load_colour = {"SEA": "systemGreenColor", "SDA": "systemOrangeColor",
                           "LSD": "systemRedColor"}.get(load, "secondaryLabelColor")
            row.update({prefix + "Time.text": time,
                        prefix + "Time.colour": "systemGreenColor" if time == "Arr" else "labelColor",
                        prefix + "Load.text": load_text, prefix + "Load.colour": load_colour,
                        prefix + "Type.text": type_text})
        rows.append(row)
    def order(row):
        n = row["uid"]
        digits = "".join(c for c in n if c.isdigit())
        return (int(digits or 0), n)
    rows.sort(key=order)
    for index, row in enumerate(rows):
        row["arrivalCell.background"] = "#80808018" if index % 2 else None
    return rows


@lru_cache(maxsize=1)
def route_services():
    return json.loads((ROOT / "routes.json").read_text())


def service_order(number):
    digits = "".join(c for c in number if c.isdigit())
    return (int(digits or 0), number)


def with_scheduled_services(code, rows):
    """Include route-listed services even when the live feed has no prediction."""
    by_number = {row["uid"]: row for row in rows}
    for number in route_services().get(code, []):
        if number not in by_number:
            by_number[number] = arrival_rows([{"no": number}], False)[0]
    def order(number):
        row = by_number[number]
        has_eta = any(row[p + "Time.text"] != "—" for p in ("first", "second", "third"))
        return (not has_eta, service_order(number))

    merged = []
    for number in sorted(by_number, key=order):
        row = by_number[number]
        row["arrivalCell.background"] = "#80808018" if len(merged) % 2 else None
        merged.append(row)
    return merged


def stop_rows(found):
    return [{"uid": code, "stopName.text": name, "stopDetail.text": f"{code}  ·  {road}  ·  {round(dist)} m"
             if dist is not None else f"{code}  ·  {road}", "code": code}
            for dist, code, name, road in found]


def update(ids):
    return {"update": {"ids": ids}}


def arrival_update(code):
    if not code or not code.isdigit() or len(code) != 5:
        return {"arrivals": {"data": {"type": "basic", "src": []}}, "arrivalStatus": {"text": "Select a stop"}}
    data = stops().get(code)
    heading = f"{code}  ·  {data[2]}" if data else code
    try:
        services, official = fetch_services(code)
        live_rows = arrival_rows(services, official)
        has_live_eta = any(row[p + "Time.text"] != "—" for row in live_rows for p in ("first", "second", "third"))
        rows = with_scheduled_services(code, live_rows)
        status = f"{heading}  ·  Updated {datetime.now().astimezone():%H:%M:%S}"
        if not has_live_eta:
            status = f"{heading}  ·  No live arrivals reported"
    except ValueError as exc:
        rows = []
        status = f"{heading}  ·  {exc}"
    return {"arrivals": {"data": {"type": "basic", "src": rows}}, "arrivalStatus": {"text": status}}


def search_stops(query, data, limit=100):
    terms = query.casefold().split()
    if not terms:
        return [], 0
    matches = []
    for code, (_, _, name, road) in data.items():
        searchable = f"{code} {name} {road}".casefold()
        if all(term in searchable for term in terms):
            matches.append((None, code, name, road))
    query = query.strip().casefold()
    matches.sort(key=lambda row: (row[1] != query, not row[2].casefold().startswith(query),
                                  row[2].casefold(), row[1]))
    return matches[:limit], len(matches)


def search(query, cached_nearby=""):
    if not query.strip():
        if not cached_nearby:
            return load("")
        try:
            found = json.loads(cached_nearby)
        except (ValueError, TypeError):
            return load("")
        return show_nearby(found)
    found, total = search_stops(query, stops())
    rows = stop_rows(found)
    status = f"{total} stops found" if total <= len(rows) else f"Showing {len(rows)} of {total} stops"
    ids = {"stops": {"data": {"type": "basic", "src": rows}, "select": rows[0]["uid"] if rows else ""},
           "stopStatus": {"text": status}}
    ids.update(arrival_update(rows[0]["uid"] if rows else ""))
    return {**update(ids), "variables": {"selectedCode": rows[0]["uid"] if rows else ""}}


def load(query):
    data = stops()
    query = query.strip()
    if query:
        if len(query) != 5 or not query.isdigit() or query not in data:
            raise ValueError("Enter a valid 5-digit Singapore bus stop code.")
        x, y, name, road = data[query]
        found = [(None, query, name, road)]
    else:
        lat, lon = location()
        found = nearby(lat, lon, data)
    if not query:
        result = show_nearby(found)
        result.setdefault("variables", {}).update({"nearbyStops": json.dumps(found, ensure_ascii=False)})
        return result
    return show_stops(found, query)


def show_stops(found, query=""):
    rows = stop_rows(found)
    ids = {"searchField": {"text": query},
           "stops": {"data": {"type": "basic", "src": rows}, "select": rows[0]["uid"] if rows else ""},
           "stopStatus": {"text": f"{len(rows)} stops found" if rows else "No stops within 2 km. Search by name or code."}}
    ids.update(arrival_update(rows[0]["uid"] if rows else ""))
    return {**update(ids), "variables": {"selectedCode": rows[0]["uid"] if rows else ""}}


def show_nearby(found):
    return show_stops(found)


def selection_update(code):
    """Coalesce rapid selection changes and discard responses for older stops."""
    if not code or not code.isdigit() or len(code) != 5:
        return update({"arrivals": {"data": {"type": "basic", "src": []}},
                       "arrivalStatus": {"text": "Select a stop"}})
    marker = Path(tempfile.gettempdir()) / f"sg-bus-selection-{os.getuid()}-{os.getppid()}"
    token = uuid.uuid4().hex
    try:
        marker.write_text(token)
        time.sleep(0.15)
        if marker.read_text() != token:
            return update({})
        ids = arrival_update(code)
        if marker.read_text() != token:
            return update({})
        return update(ids)
    except OSError:
        return update(arrival_update(code))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    try:
        if mode == "load":
            result = load(arg)
            result.setdefault("variables", {}).update({"searchQuery": arg})
        elif mode == "refresh":
            result = update(arrival_update(arg))
        elif mode == "search":
            result = search(arg, sys.argv[3] if len(sys.argv) > 3 else "")
            result.setdefault("variables", {}).update({"searchQuery": arg})
        elif mode == "arrivals":
            result = selection_update(arg)
        else:
            raise ValueError("Unknown action")
    except ValueError as exc:
        result = update({"stopStatus": {"text": str(exc)}, "arrivalStatus": {"text": "Select a stop"},
                         "stops": {"data": {"type": "basic", "src": []}},
                         "arrivals": {"data": {"type": "basic", "src": []}}})
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
