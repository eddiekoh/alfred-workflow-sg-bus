import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("bus", Path(__file__).resolve().parents[1] / "Workflow/bus.py")
bus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bus)


class BusTests(unittest.TestCase):
    def test_nearby_sorted_and_bounded(self):
        data = {"10001": [103.8, 1.3, "Near", "Road"],
                "10002": [103.801, 1.3, "Next", "Road"],
                "10003": [104.8, 1.3, "Far", "Road"]}
        found = bus.nearby(1.3, 103.8, data)
        self.assertEqual([row[1] for row in found], ["10001", "10002"])
        self.assertAlmostEqual(found[0][0], 0)
        self.assertEqual(len(bus.nearby(1.3, 103.8, data, limit=1)), 1)

    def test_arrivals_both_formats(self):
        now = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)
        official = [{"ServiceNo": "15",
                     "NextBus": {"EstimatedArrival": "2026-12-20T16:00:30+08:00", "Load": "SEA", "Type": "DD"},
                     "NextBus2": {"EstimatedArrival": "2026-12-20T16:07:00+08:00", "Load": "SDA", "Type": "SD"},
                     "NextBus3": {"EstimatedArrival": "2026-12-20T16:12:00+08:00", "Load": "LSD", "Type": "BD"}}]
        row = bus.arrival_rows(official, True, now)[0]
        self.assertEqual(row["firstTime.text"], "Arr")
        self.assertEqual(row["firstTime.colour"], "systemGreenColor")
        self.assertEqual(row["secondTime.text"], "7 min")
        self.assertEqual(row["thirdTime.text"], "12 min")
        self.assertEqual(row["firstType.text"], "Double deck")
        self.assertEqual(row["secondType.text"], "Single deck")
        self.assertEqual(row["thirdType.text"], "Bendy bus")
        self.assertEqual(row["secondLoad.text"], "Standing")
        self.assertEqual(row["thirdLoad.text"], "Limited standing")
        public = [{"no": "15", "next": {"time": "2026-12-20T16:00:30+08:00", "load": "SEA", "type": "DD"},
                   "next2": {"time": "2026-12-20T16:07:00+08:00", "load": "SDA", "type": "SD"},
                   "next3": {"time": "2026-12-20T16:12:00+08:00", "load": "LSD", "type": "BD"}}]
        self.assertEqual(bus.arrival_rows(public, False, now), [row])

    def test_minutes_round_down(self):
        now = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)
        self.assertEqual(bus.minutes("2026-12-20T16:04:10+08:00", now), "4 min")
        self.assertEqual(bus.minutes("2026-12-20T16:00:40+08:00", now), "Arr")

    def test_route_services_without_live_eta(self):
        live = bus.arrival_rows([{"no": "15", "next": {"time": "2026-12-20T08:05:00Z"}}], False,
                                datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc))
        with patch.object(bus, "route_services", return_value={"44709": ["1", "15", "922"]}):
            rows = bus.with_scheduled_services("44709", live)
        self.assertEqual([r["uid"] for r in rows], ["15", "1", "922"])
        self.assertEqual(rows[1]["firstTime.text"], "—")

    def test_missing_bus_details(self):
        row = bus.arrival_rows([{"no": "15", "next": {}}], False)[0]
        self.assertEqual(row["secondTime.text"], "—")
        self.assertEqual(row["thirdLoad.text"], "—")
        self.assertEqual(row["thirdType.text"], "—")

    def test_search_by_code_name_and_road(self):
        data = {"44771": [103.77, 1.38, "Fajar Stn", "Fajar Rd"],
                "44779": [103.77, 1.38, "Opp Fajar Stn", "Fajar Rd"]}
        found, total = bus.search_stops("fajar rd", data)
        self.assertEqual(total, 2)
        self.assertEqual(bus.search_stops("44779", data)[0][0][1], "44779")
        self.assertEqual(bus.search_stops("opp fajar", data)[0][0][1], "44779")
        with patch.object(bus, "fetch_services", return_value=([], False)):
            ids = bus.search("44771")["update"]["ids"]
            self.assertEqual(ids["stops"]["select"], "44771")
        with patch.object(bus, "fetch_services", return_value=([], False)):
            cached = '[[120, "44771", "Fajar Stn", "Fajar Rd"]]'
            ids = bus.search("", cached)["update"]["ids"]
            self.assertEqual(ids["stops"]["select"], "44771")
            self.assertIn("120 m", ids["stops"]["data"]["src"][0]["stopDetail.text"])

    def test_alternating_arrivals(self):
        rows = bus.arrival_rows([{"no": "10"}, {"no": "11"}, {"no": "12"}], False)
        self.assertIsNone(rows[0]["arrivalCell.background"])
        self.assertEqual(rows[1]["arrivalCell.background"], "#80808018")
        self.assertIsNone(rows[2]["arrivalCell.background"])

    def test_empty_nearby_cache(self):
        ids = bus.search("", "[]")["update"]["ids"]
        self.assertEqual(ids["stops"]["data"]["src"], [])

    def test_nearby_load_keeps_selected_code(self):
        with patch.object(bus, "location", return_value=(1.38, 103.77)), \
             patch.object(bus, "nearby", return_value=[(120, "44709", "Blk 547C", "Segar Rd")]), \
             patch.object(bus, "fetch_services", return_value=([], False)):
            result = bus.load("")
        self.assertEqual(result["variables"]["selectedCode"], "44709")
        self.assertIn("nearbyStops", result["variables"])

    def test_selection_skips_superseded_fetch(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bus.tempfile, "gettempdir", return_value=tmp), \
             patch.object(bus.time, "sleep", side_effect=lambda _: next(Path(tmp).iterdir()).write_text("newer")), \
             patch.object(bus, "fetch_services") as fetch:
            self.assertEqual(bus.selection_update("44709")["update"]["ids"], {})
            fetch.assert_not_called()

    def test_selection_returns_arrivals(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bus.tempfile, "gettempdir", return_value=tmp), \
             patch.object(bus.time, "sleep"), \
             patch.object(bus, "fetch_services", return_value=([{"no": "922"}], False)):
            ids = bus.selection_update("44709")["update"]["ids"]
            self.assertEqual(ids["arrivals"]["data"]["src"][0]["uid"], "922")

    def test_refresh_selected_stop(self):
        with patch.object(bus, "fetch_services", return_value=([{"no": "922"}], False)), \
             patch.object(bus.sys, "argv", ["bus.py", "refresh", "44709"]):
            import contextlib, io, json
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                bus.main()
        ids = json.loads(output.getvalue())["update"]["ids"]
        self.assertEqual(ids["arrivals"]["data"]["src"][0]["uid"], "922")
        self.assertIn("44709", ids["arrivalStatus"]["text"])

    def test_manual_stop_and_errors(self):
        with patch.object(bus, "fetch_services", return_value=([], False)):
            ids = bus.load("83139")["update"]["ids"]
            self.assertEqual(ids["stops"]["select"], "83139")
            self.assertIn("No live arrivals", ids["arrivalStatus"]["text"])
        with self.assertRaises(ValueError):
            bus.load("invalid")

    def test_bundled_data(self):
        data = bus.stops()
        self.assertGreater(len(data), 5000)
        self.assertTrue(all(len(code) == 5 and code.isdigit() and len(row) == 4
                            for code, row in data.items()))

    def test_feed_failure_clears_old_results(self):
        with patch.object(bus, "fetch_services", side_effect=ValueError("Offline")):
            ids = bus.arrival_update("83139")
            self.assertEqual(ids["arrivals"]["data"]["src"], [])
            self.assertIn("Offline", ids["arrivalStatus"]["text"])


if __name__ == "__main__":
    unittest.main()
