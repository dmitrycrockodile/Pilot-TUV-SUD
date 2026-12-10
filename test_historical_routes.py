import unittest

from historical_routes import load_historical_routes


class HistoricalRoutesTests(unittest.TestCase):
    def test_three_targets_and_exact_saved_values(self):
        rows = load_historical_routes()
        self.assertEqual(len(rows), 27)
        expected = {"HAS4": 177.5, "Brettner": 1679.4, "Hertel": 1094.8}
        for target, seconds in expected.items():
            matches = load_historical_routes(target)
            self.assertEqual(len(matches), 9)
            station = next(r for r in matches if "Friedenstraße" in r["station"]["name"])
            self.assertEqual(station["seconds"], seconds)
            self.assertEqual(station["direction"], "target_to_station")
            self.assertEqual(station["destination"], {"lat": 49.0101644, "lon": 12.0904413})
            self.assertEqual(station["within_15_minutes"], seconds <= 900)
            self.assertIn("routes.json", station["evidence"]["source_file"])
            self.assertIn("routing.openstreetmap.de", station["evidence"]["route_url"])
        self.assertEqual(load_historical_routes("unknown"), [])

    def test_status_and_direction_are_preserved(self):
        rows = load_historical_routes("HAS4")
        candidate = next(r for r in rows if "Nittenau" in r["station"]["name"])
        self.assertIn("Кандидат OSM", candidate["station_status"])
        self.assertEqual(candidate["origin"], {"lat": 49.011138916016, "lon": 12.070284843445})
        self.assertEqual(candidate["seconds"], 1941.7)
        self.assertFalse(candidate["within_15_minutes"])
        self.assertTrue(candidate["evidence"]["official_url"])

    def test_returns_independent_records(self):
        rows = load_historical_routes()
        rows[0]["origin"]["lat"] = 0
        self.assertNotEqual(load_historical_routes()[0]["origin"]["lat"], 0)


if __name__ == "__main__":
    unittest.main()
