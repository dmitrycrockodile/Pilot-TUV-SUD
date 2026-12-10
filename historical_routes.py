"""Offline representative historical road-route results.

``load_historical_routes(target=None)`` returns fresh dictionaries, optionally
filtered by exact target ID (HAS4, Brettner, Hertel); an unknown ID returns [].
Each record contains target, station, direction, origin and destination
coordinates (lat/lon), seconds, km, within_15_minutes, station_status and
evidence. Seconds and the threshold flag are the saved original values, not
estimates derived from rounded minutes. Evidence URLs are references only and
are never fetched. The CLI prints the same records as UTF-8 JSON.

The 27 records cover nine sites for each of three targets, not a complete
search or a current availability claim. They come from TUVSUD_SCOPE_2026-11-21/routes.json
and Данные/Маршруты/TUVSUD_маршруты.md in the comparison project. That report
specifies target-to-station direction, unlike the general project context which
describes station-to-target routes. Do not reverse or merge the two datasets.
OSRM/FOSSGIS modelled driving on OSM without live traffic on 2026-11-21;
coordinates represent sites/buildings, not verified entrances. Status describes
station evidence, not route success or proof of customer relationships. The
source says the official site was blocked; an official URL is not evidence of a
successful official verification. © OpenStreetMap contributors, ODbL.
"""

import json
from pathlib import Path
from urllib.parse import urlsplit

_DATA = Path(__file__).with_name("historical_routes_data.json")
_SOURCE = "Доказательства/TUVSUD_SCOPE_2026-11-21/routes.json"
_REPORT = "Данные/Маршруты/TUVSUD_маршруты.md"


def load_historical_routes(target=None):
    """Return saved records for an exact target ID, or all records if None."""
    rows = json.loads(_DATA.read_text(encoding="utf-8"))
    result = []
    for row in rows:
        if target is not None and row["origin"] != target:
            continue
        # OSRM request path encodes origin then destination, in lon,lat order.
        pair = urlsplit(row["route_url"]).path.rsplit("/", 1)[-1]
        origin, destination = pair.split(";")
        lon, lat = map(float, origin.split(","))
        destination_lon, destination_lat = map(float, destination.split(","))
        if (destination_lon, destination_lat) != (row["lon"], row["lat"]):
            raise ValueError("Saved route URL destination disagrees with station coordinates")
        result.append({
            "target": row["origin"],
            "station": {"name": row["name"], "address": row["address"]},
            "direction": "target_to_station",
            "origin": {"lat": lat, "lon": lon},
            "destination": {"lat": destination_lat, "lon": destination_lon},
            "seconds": row["seconds"],
            "km": row["km"],
            "within_15_minutes": row["under15"],
            "station_status": row["status"],
            "evidence": {"source_file": _SOURCE, "report_file": _REPORT,
                         "station_url": row["source"],
                         "official_url": row["official"] or None,
                         "route_url": row["route_url"],
                         "date": "2026-11-21", "model": "OSRM/FOSSGIS"},
        })
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", help="Exact target ID, e.g. HAS4")
    args = parser.parse_args()
    print(json.dumps(load_historical_routes(args.target), ensure_ascii=False, indent=2))
