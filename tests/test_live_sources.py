import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import live_sources as live


NOW = datetime(2026, 12, 12, 16, tzinfo=timezone.utc)
START = (NOW - timedelta(hours=2)).isoformat()
END = (NOW + timedelta(hours=2)).isoformat()
ISSUED = (NOW - timedelta(hours=3)).isoformat()
POINT = "37.4345,-118.7474"
GRID = "https://api.weather.gov/gridpoints/REV/43,40/forecast"
ALERTS = f"{live.NWS}/alerts?active=true&point={POINT}"
ROAD = "https://cwwp2.dot.ca.gov/data/d9/lcs/lcsStatusD09.json"
RING = [[-120, 36], [-118, 36], [-118, 38], [-120, 38], [-120, 36]]


def closure_record(county="Mono", route="US-395"):
    return {"lcs": {
        "recordTimestamp": {"recordEpoch": int(NOW.timestamp()) - 300},
        "location": {"begin": {"beginCounty": county, "beginRoute": route, "beginLocationName": "A road"},
                     "end": {"endLocationName": "B road"}},
        "closure": {"typeOfClosure": "Lane", "code1098": {"isCode1098": "false"},
                    "code1022": {"isCode1022": "false"},
                    "closureTimestamp": {"closureStartEpoch": int(NOW.timestamp()) - 500,
                                         "closureEndEpoch": int(NOW.timestamp()) + 7200,
                                         "isClosureEndIndefinite": "false"}}}}


def feed():
    return {
        f"{live.NWS}/points/{POINT}": {"properties": {"forecast": GRID}},
        GRID: {"properties": {"updateTime": ISSUED, "periods": [
            {"startTime": START, "endTime": END, "name": "Today", "detailedForecast": "Fixture snow."}]}},
        ALERTS: {"features": [
            {"properties": {"status": "Actual", "sent": ISSUED, "effective": START, "expires": END,
                            "senderName": "NWS Reno", "headline": "Fixture warning headline"}}]},
        live.AVALANCHE_FEED: {"features": [
            {"properties": {"name": "Fixture zone", "start_date": "2026-12-12T06:00:00",
                            "end_date": "2026-12-12T12:00:00", "timezone": "America/Los_Angeles",
                            "link": "https://www.esavalanche.org/forecasts/", "warning": {"product": "warning"}},
             "geometry": {"type": "Polygon", "coordinates": [RING]}}]},
        ROAD: {"data": [closure_record()]},
    }


def cards(data):
    briefing = live.briefing("mosquito-flat", now=NOW, fetch=data.__getitem__)
    return {card["kind"]: card for card in briefing["sources"]}


class LiveSourcesTests(unittest.TestCase):
    def test_current_bulletins_include_dates_and_geographic_scope(self):
        products = cards(feed())
        for kind in ("weather", "alerts", "avalanche", "closures"):
            item = products[kind]
            self.assertEqual(item["status"], "current")
            self.assertTrue(all(item[k] for k in ("issued_at", "valid_from", "valid_until", "issuer", "scope", "fetched_at")))
        self.assertIn("snow", products["weather"]["summary"])
        self.assertIn("warning", products["avalanche"]["summary"])
        self.assertEqual(products["avalanche"]["issued_at"], "2026-12-12T14:00:00Z")
        self.assertIn("US-395", products["closures"]["scope"])
        self.assertEqual(products["access"]["status"], "reference")
        self.assertIsNone(products["access"]["fetched_at"])

    def test_old_issue_expired_alert_and_old_closure_suppress_payload(self):
        data = feed()
        data[GRID]["properties"]["updateTime"] = (NOW - timedelta(hours=25)).isoformat()
        data[ALERTS]["features"][0]["properties"]["ends"] = (NOW - timedelta(seconds=1)).isoformat()
        data[ROAD]["data"][0]["lcs"]["recordTimestamp"]["recordEpoch"] -= 3600
        products = cards(data)
        for kind in ("weather", "alerts", "closures"):
            self.assertEqual(products[kind]["status"], "stale")
            self.assertNotIn("Fixture", products[kind]["summary"])
            self.assertNotIn("A road", products[kind]["summary"])

    def test_zone_multipolygon_holes_expiry_and_missing_validity(self):
        data = feed()
        zone = data[live.AVALANCHE_FEED]["features"][0]
        zone["geometry"] = {"type": "MultiPolygon", "coordinates": [[RING, RING]]}
        self.assertEqual(cards(data)["avalanche"]["status"], "unavailable")
        zone["geometry"] = {"type": "MultiPolygon", "coordinates": [[RING]]}
        zone["properties"]["end_date"] = "2026-12-12T07:00:00"
        self.assertEqual(cards(data)["avalanche"]["status"], "stale")
        zone["properties"]["end_date"] = None
        self.assertEqual(cards(data)["avalanche"]["status"], "unavailable")

    def test_future_issue_and_unstarted_bulletin_are_withheld(self):
        data = feed()
        data[GRID]["properties"]["updateTime"] = (NOW + timedelta(minutes=3)).isoformat()
        data[ALERTS]["features"][0]["properties"]["effective"] = (NOW + timedelta(minutes=5)).isoformat()
        products = cards(data)
        for kind in ("weather", "alerts"):
            self.assertEqual(products[kind]["status"], "unavailable")
            self.assertNotIn("Fixture", products[kind]["summary"])

    def test_point_on_zone_boundary_is_not_assigned(self):
        data = feed()
        area = live.locations()[0]
        ring = [[area["longitude"], 36], [-118, 36], [-118, 38],
                [area["longitude"], 38], [area["longitude"], 36]]
        data[live.AVALANCHE_FEED]["features"][0]["geometry"]["coordinates"] = [ring]
        self.assertEqual(cards(data)["avalanche"]["status"], "unavailable")

    def test_closure_county_and_canceled_work_excluded(self):
        data = feed()
        canceled = closure_record()
        canceled["lcs"]["closure"]["code1022"]["isCode1022"] = "true"
        data[ROAD]["data"] = [closure_record("Kern"), closure_record(route="SR-120"), canceled]
        self.assertEqual(cards(data)["closures"]["status"], "reference")

    def test_missing_location_name_preserves_other_closures_and_facility_scope(self):
        data = feed()
        highway = closure_record("Inyo")
        highway["lcs"]["location"]["end"] = {"endLocationName": "", "endFreeFormDescription": "Pm 31.091"}
        highway["lcs"]["closure"].update(facility="Conventional Hwy", typeOfClosure="One-Way Traffic")
        rest_area = closure_record("Mono")
        rest_area["lcs"]["closure"].update(facility="Rest Area", typeOfClosure="Full")
        rest_area["lcs"]["location"]["end"] = {"endPostmilePrefix": "R", "endPostmile": "17.871"}
        data[ROAD]["data"] = [rest_area, highway]
        result = live.briefing("mosquito-flat", now=NOW, fetch=data.__getitem__)
        cards = [item for item in result["sources"] if item["kind"] == "closures"]
        self.assertEqual([card["status"] for card in cards], ["current", "current"])
        self.assertIn("Rest Area", cards[0]["summary"])
        self.assertIn("postmile R17.871", cards[0]["summary"])
        self.assertIn("One-Way Traffic", cards[1]["summary"])
        self.assertIn("Pm 31.091", cards[1]["summary"])

    def test_no_fetch_from_unexpected_forecast_host(self):
        data = feed()
        bad_url = "https://api.weather.gov.example.org/gridpoints/REV/43,40/forecast"
        data[f"{live.NWS}/points/{POINT}"]["properties"]["forecast"] = bad_url
        fetch = Mock(side_effect=data.__getitem__)
        result = live.briefing("mosquito-flat", now=NOW, fetch=fetch)
        self.assertNotIn((bad_url,), [c.args for c in fetch.call_args_list])
        self.assertEqual(result["sources"][0]["status"], "unavailable")
        self.assertEqual(result["sources"][1]["status"], "current")

    def test_no_active_alert_and_malformed_response_are_distinct(self):
        data = feed()
        data[ALERTS] = {"features": []}
        self.assertEqual(cards(data)["alerts"]["status"], "reference")
        data[ALERTS] = {"features": {}}
        self.assertEqual(cards(data)["alerts"]["status"], "unavailable")

    def test_offline_manual_links_and_unsupported_area(self):
        fetch = Mock(side_effect=OSError("offline"))
        results = live.briefing("joshua-tree", fetch=fetch, now=NOW)
        kinds = {c["kind"]: c for c in results["sources"]}
        self.assertIsNone(kinds["avalanche"]["fetched_at"])
        self.assertEqual(kinds["avalanche"]["status"], "reference")
        self.assertTrue(all(c["url"].startswith("https://") for c in results["sources"]))
        self.assertNotIn("current", {c["status"] for c in results["sources"]})
        fetch.reset_mock()
        with self.assertRaises(ValueError):
            live.briefing("https://example.org", fetch=fetch)
        fetch.assert_not_called()
        self.assertEqual(len(live.locations()), 2)


if __name__ == "__main__":
    unittest.main()
