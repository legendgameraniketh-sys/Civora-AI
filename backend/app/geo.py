"""Location context from OpenStreetMap (Nominatim geocoding + Overpass nearby features).

Results are public OSM data and are labelled as unverified wherever they are shown.
"""
from __future__ import annotations

import httpx

from .config import ENABLE_OSM, OSM_USER_AGENT

# key -> (OSM tag, allowed values or None for "any value")
FEATURES: dict[str, tuple[str, list[str] | None]] = {
    "schools": ("amenity", ["school", "college", "university", "kindergarten"]),
    "hospitals": ("amenity", ["hospital", "clinic"]),
    "water": ("natural", ["water", "wetland"]),
    "waterways": ("waterway", ["river", "canal", "stream"]),
    "heritage": ("historic", None),
    "protected_areas": ("boundary", ["protected_area"]),
    "forest": ("landuse", ["forest"]),
    "farmland": ("landuse", ["farmland", "orchard"]),
    "residential": ("landuse", ["residential"]),
}


def _filter(tag: str, values: list[str] | None) -> str:
    return f'["{tag}"]' if values is None else f'["{tag}"~"^({"|".join(values)})$"]'


async def lookup(location: str, radius_m: int = 1500) -> dict:
    if not ENABLE_OSM:
        return {"status": "disabled", "note": "OpenStreetMap lookups are disabled (CIVORA_ENABLE_OSM=false)."}
    if not location.strip():
        return {"status": "unavailable", "note": "No location provided."}
    headers = {"User-Agent": OSM_USER_AGENT}
    try:
        async with httpx.AsyncClient(timeout=10, headers=headers) as client:
            r = await client.get("https://nominatim.openstreetmap.org/search", params={"q": location, "format": "json", "limit": 1})
            r.raise_for_status()
            results = r.json()
            if not results:
                return {"status": "not_found", "note": f"OpenStreetMap could not geocode '{location}'."}
            place = results[0]
            lat, lon = float(place["lat"]), float(place["lon"])

            parts = "".join(f"nwr{_filter(t, v)}(around:{radius_m},{lat},{lon});" for t, v in FEATURES.values())
            q = f"[out:json][timeout:10];({parts});out tags center 200;"
            o = await client.post("https://overpass-api.de/api/interpreter", data={"data": q})
            o.raise_for_status()
            elements = o.json().get("elements", [])
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "note": f"OpenStreetMap lookup failed: {e}"}

    found: dict[str, list[str]] = {k: [] for k in FEATURES}
    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name") or "(unnamed)"
        for key, (tag, values) in FEATURES.items():
            if tag in tags and (values is None or tags[tag] in values):
                if name not in found[key] and len(found[key]) < 8:
                    found[key].append(name)
    return {
        "status": "ok",
        "lat": lat,
        "lon": lon,
        "display_name": place.get("display_name", ""),
        "radius_m": radius_m,
        "features": {k: v for k, v in found.items() if v},
        "note": "Public OpenStreetMap data; may be incomplete or outdated (unverified).",
    }
