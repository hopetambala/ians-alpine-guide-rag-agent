"""On-demand, point-specific official sources for Ian's course preparation."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

UTC = timezone.utc
NWS = "https://api.weather.gov"
CALTRANS = "https://roads.dot.ca.gov/"
AVALANCHE = "https://www.esavalanche.org/forecasts/"
AVALANCHE_FEED = "https://api.avalanche.org/v2/public/products/map-layer/ESAC"


@dataclass(frozen=True)
class Area:
    id: str
    name: str
    latitude: float
    longitude: float
    district: int
    route: str
    counties: tuple
    land_manager: str
    land_url: str

    def public(self):
        return {key: getattr(self, key) for key in ("id", "name", "latitude", "longitude")}

    @property
    def point(self):
        return f"{self.latitude},{self.longitude}"

    @property
    def weather_url(self):
        return f"https://forecast.weather.gov/MapClick.php?lat={self.latitude}&lon={self.longitude}"


_AREAS = {a.id: a for a in (
    Area("mosquito-flat", "Mosquito Flat trailhead, Eastern Sierra", 37.4345, -118.7474,
         9, "US-395", ("Mono", "Inyo"), "Inyo National Forest", "https://www.fs.usda.gov/r05/inyo/alerts"),
    Area("joshua-tree", "Hidden Valley, Joshua Tree National Park", 34.012, -116.168,
         8, "SR-62", ("San Bernardino", "Riverside"), "Joshua Tree National Park",
         "https://www.nps.gov/jotr/planyourvisit/conditions.htm"),
)}


def locations():
    return [area.public() for area in _AREAS.values()]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _get(url):
    if urlsplit(url).scheme != "https" or urlsplit(url).netloc not in {
        "api.weather.gov", "api.avalanche.org", "cwwp2.dot.ca.gov",
    }:
        raise ValueError("Unsupported source")
    req = Request(url, headers={"Accept": "application/geo+json, application/json",
                                "User-Agent": "IansAlpineGuide/1.0 (https://github.com/hopetambala/ians-alpine-guide-rag-agent)"})
    limit = 16 * 1024 * 1024
    with build_opener(NoRedirect()).open(req, timeout=4) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Source response too large")
    return json.loads(data)


def _date(value, local_zone=None):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        if not local_zone:
            raise ValueError("Missing timezone")
        stamp = stamp.replace(tzinfo=ZoneInfo(local_zone))
        if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
            raise ValueError("Ambiguous local time")
    return stamp.astimezone(UTC)


def _iso(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _epoch(value):
    return datetime.fromtimestamp(int(value), UTC)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing source text")
    return value.strip()


def _card(kind, title, issuer, url, scope, now):
    return dict(kind=kind, title=title, issuer=issuer, url=url, scope=scope, fetched_at=_iso(now),
                status="unavailable", issued_at=None, valid_from=None, valid_until=None,
                summary="A current product could not be verified. Check the publisher directly.")


def _dated(card, issued, start, until, now, summary, freshness=None):
    if issued > now or start >= until:
        raise ValueError("Invalid source dates")
    card = dict(card, issued_at=_iso(issued), valid_from=_iso(start), valid_until=_iso(until))
    if now >= until or (freshness is not None and now >= issued + freshness):
        return dict(card, status="stale", summary="The source has expired or exceeded its freshness window. Refresh with the publisher.")
    if start > now:
        return dict(card, summary="The published interval has not started. Check the publisher for the applicable bulletin.")
    if freshness:
        card["valid_until"] = _iso(min(until, issued + freshness))
    return dict(card, status="current", summary=summary)


def _weather(card, area, now, fetch):
    endpoint = fetch(f"{NWS}/points/{area.point}")["properties"]["forecast"]
    if not re.fullmatch(r"https://api\.weather\.gov/gridpoints/[A-Z0-9]{3}/-?\d+,-?\d+/forecast", endpoint):
        raise ValueError("Unexpected forecast grid URL")
    props = fetch(endpoint)["properties"]
    issued = _date(props["updateTime"])
    for period in props["periods"]:
        start, end = _date(period["startTime"]), _date(period["endTime"])
        if start <= now < end:
            return [_dated(card, issued, start, end, now,
                           _text(period["name"]) + " — " + _text(period["detailedForecast"]), timedelta(days=1))]
    return [dict(card, status="stale", issued_at=_iso(issued), summary="No forecast period covers the current time.")]


def _alerts(card, area, now, fetch):
    collection = fetch(f"{NWS}/alerts?active=true&point={area.point}")
    if not isinstance(collection["features"], list):
        raise ValueError("Invalid alerts collection")
    cards = []
    for feature in collection["features"]:
        p = feature["properties"]
        if p["status"] != "Actual" or p.get("messageType") == "Cancel":
            continue
        end = _date(p["expires"])
        if p.get("ends"):
            end = min(end, _date(p["ends"]))
        cards.append(_dated(dict(card, issuer=_text(p["senderName"])), _date(p["sent"]),
                            _date(p["effective"]), end, now, _text(p["headline"])))
    return cards or [dict(card, status="reference", summary="No actual alert was returned for this point. Recheck the NWS alerts before travel.")]


def _inside_ring(ring, x, y):
    if len(ring) < 4 or ring[0] != ring[-1]:
        raise ValueError("Invalid forecast zone")
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
        if min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            if abs((x-x1) * (y2-y1) - (y-y1) * (x2-x1)) < 1e-12:
                raise ValueError("Point lies on a zone boundary")
    return inside


def _covers(geometry, area):
    shape = geometry["type"]
    if shape not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Unsupported forecast zone")
    polygons = [geometry["coordinates"]] if shape == "Polygon" else geometry["coordinates"]
    return any(_inside_ring(polygon[0], area.longitude, area.latitude) and
               not any(_inside_ring(hole, area.longitude, area.latitude) for hole in polygon[1:])
               for polygon in polygons)


def _avalanche(card, area, now, fetch):
    if area.id != "mosquito-flat":
        return [dict(card, status="reference", fetched_at=None, url="https://avalanche.org/", issuer="National Avalanche Center",
                     summary="This briefing has no zone-specific avalanche product for this point. Locate the relevant forecast for any snow travel.")]
    zones = [feature["properties"] for feature in fetch(AVALANCHE_FEED)["features"]
             if _covers(feature["geometry"], area)]
    if len(zones) != 1:
        return [dict(card, summary="A single published forecast zone could not be matched to this point. Consult the center map.")]
    zone = zones[0]
    url = zone.get("link") or ""
    if urlsplit(url).scheme == "https" and urlsplit(url).netloc in {"www.esavalanche.org", "esavalanche.org"}:
        card = dict(card, url=url)
    if zone.get("center_id", "ESAC") != "ESAC":
        raise ValueError("Unexpected issuing center")
    if not zone.get("start_date") or not zone.get("end_date"):
        return [dict(card, summary="The center did not supply a dated forecast for this zone. Read its latest notices.")]
    local_zone = zone.get("timezone")
    if local_zone not in (None, "America/Los_Angeles"):
        raise ValueError("Unexpected center timezone")
    start, end = _date(zone["start_date"], local_zone), _date(zone["end_date"], local_zone)
    name = _text(zone["name"])
    card = dict(card, scope=f"{name} forecast zone containing {area.name}")
    summary = f"The center lists a bulletin for {name}. Read the full forecast for elevation bands, avalanche problems and travel advice."
    if (zone.get("warning") or {}).get("product"):
        summary += " The center also lists a special alert or warning. Read it directly."
    return [_dated(card, start, start, end, now, summary)]


def _road_location(location, side):
    for field in ("LocationName", "FreeFormDescription"):
        value = location.get(side + field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    postmile = location.get(side + "Postmile")
    if postmile:
        return f"postmile {location.get(side + 'PostmilePrefix') or ''}{postmile}"
    return f"an unspecified {side} point"


def _closures(card, area, now, fetch):
    url = f"https://cwwp2.dot.ca.gov/data/d{area.district}/lcs/lcsStatusD{area.district:02}.json"
    records = fetch(url)["data"]
    if not isinstance(records, list) or not records:
        return [card]
    cards = []
    fresh_window = timedelta(minutes=20)
    district_times = []
    for row in records:
        lcs = row["lcs"]
        updated = _epoch(lcs["recordTimestamp"]["recordEpoch"])
        district_times.append(updated)
        begin = lcs["location"]["begin"]
        if begin["beginCounty"] not in area.counties or begin["beginRoute"] != area.route:
            continue
        closure = lcs["closure"]
        is_lifted = str(closure["code1098"]["isCode1098"]).lower()
        is_canceled = str(closure["code1022"]["isCode1022"]).lower()
        if is_lifted != "false" or is_canceled != "false":
            continue
        dates = closure["closureTimestamp"]
        start = _epoch(dates["closureStartEpoch"])
        indefinite = str(dates["isClosureEndIndefinite"]).lower() == "true"
        end = updated + fresh_window if indefinite else _epoch(dates["closureEndEpoch"])
        if not start <= now < end:
            continue
        label = _text(closure["typeOfClosure"])
        segment = _road_location(begin, "begin") + " to " + _road_location(lcs["location"].get("end") or {}, "end")
        facility = closure.get("facility") or "facility unspecified"
        summary = (f"{area.route}, {begin['beginCounty']} County — {facility}. "
                   f"Caltrans lists “{label}” for {segment}. Check Caltrans for field status.")
        cards.append(_dated(card, updated, start, end, now, summary, fresh_window))
    if cards:
        return cards
    newest = max(district_times)
    if newest > now:
        return [card]
    if now >= newest + fresh_window:
        return [dict(card, status="stale", issued_at=_iso(newest), valid_until=_iso(newest + fresh_window),
                     summary="The district closure feed has exceeded its freshness window. Check Caltrans directly.")]
    return [dict(card, status="reference", issued_at=_iso(newest), valid_until=_iso(newest + fresh_window),
                 summary="No matching scheduled closure window was found. Check Caltrans and the land manager for access.")]


def briefing(location_id, *, fetch=None, now=None):
    """Fetch each approved publisher independently. Time and JSON transport can be injected for testing."""
    if not isinstance(location_id, str) or location_id not in _AREAS:
        raise ValueError("Choose a location from locations().")
    area = _AREAS[location_id]
    now = now or datetime.now(UTC)
    if now.utcoffset() is None:
        raise ValueError("Use a timezone-aware clock.")
    fetch = fetch or _get
    sources = [
        (_weather, _card("weather", "Point forecast", "National Weather Service", area.weather_url, area.name, now)),
        (_alerts, _card("alerts", "Weather alerts", "National Weather Service", area.weather_url, area.name, now)),
        (_avalanche, _card("avalanche", "Avalanche bulletin", "Eastern Sierra Avalanche Center", AVALANCHE, area.name, now)),
        (_closures, _card("closures", "Scheduled highway closures", "Caltrans", CALTRANS,
                          f"{area.route} in {' and '.join(area.counties)} counties, District {area.district}", now)),
    ]

    def retrieve(job):
        read, card = job
        try:
            return read(card, area, now, fetch)
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
            return [card]

    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        cards = [card for result in pool.map(retrieve, sources) for card in result]
    land = _card("access", "Land-manager orders and access", area.land_manager, area.land_url, area.name, now)
    cards.append(dict(land, status="reference", fetched_at=None,
                      summary="Open the land manager’s current conditions and orders. Confirm trail, local road and permit restrictions directly."))
    return dict(location=area.public(), fetched_at=_iso(now), sources=cards,
                limitation="These example points support course preparation. A trailhead forecast and highway work list cannot establish route safety or grant travel clearance.",
                preparation=["Which meeting point, date, route and elevation range has the instructor confirmed?",
                             "Which official products cover those places and times, and when will you check them again?",
                             "Which access restrictions or missing bulletins do you need to ask the organizer about?"])
