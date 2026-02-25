from __future__ import annotations
import requests

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

OVERPASS_QUERY = """
[out:json][timeout:30];
area["name"="San Diego"]["admin_level"="8"]->.sd;
(
  node["shop"="supermarket"](area.sd);
  way["shop"="supermarket"](area.sd);
  node["shop"="grocery"](area.sd);
  way["shop"="grocery"](area.sd);
  node["shop"="health_food"](area.sd);
  way["shop"="health_food"](area.sd);
);
out center tags;
"""

# Maps a substring pattern (lowercase) to a canonical chain name
CHAIN_PATTERNS = {
    "sprouts": "Sprouts",
    "whole foods": "Whole Foods",
    "wholefoods": "Whole Foods",
    "ralphs": "Ralphs",
    "ralph's": "Ralphs",
    "vons": "Vons",
    "albertsons": "Albertsons",
    "walmart": "Walmart",
    "wal-mart": "Walmart",
    "target": "Target",
    "trader joe": "Trader Joe's",
    "trader joes": "Trader Joe's",
    "smart & final": "Smart & Final",
    "smart and final": "Smart & Final",
    "stater bros": "Stater Bros.",
    "stater brother": "Stater Bros.",
    "food 4 less": "Food 4 Less",
    "food4less": "Food 4 Less",
    "costco": "Costco",
    "winco": "WinCo",
    "grocery outlet": "Grocery Outlet",
    "aldi": "Aldi",
    "bristol farms": "Bristol Farms",
    "jimbo": "Jimbo's",
    "north park produce": "North Park Produce",
    "mitsuwa": "Mitsuwa",
    "nijiya": "Nijiya",
    "zion market": "Zion Market",
    "h mart": "H Mart",
    "99 ranch": "99 Ranch",
}

FALLBACK_STORES = [
    {"name": "Sprouts Farmers Market", "chain": "Sprouts", "lat": 32.7157, "lon": -117.1611},
    {"name": "Whole Foods Market", "chain": "Whole Foods", "lat": 32.7448, "lon": -117.1536},
    {"name": "Ralphs", "chain": "Ralphs", "lat": 32.7522, "lon": -117.1320},
    {"name": "Vons", "chain": "Vons", "lat": 32.7143, "lon": -117.1589},
    {"name": "Albertsons", "chain": "Albertsons", "lat": 32.7384, "lon": -117.1396},
    {"name": "Walmart Supercenter", "chain": "Walmart", "lat": 32.6878, "lon": -117.0602},
    {"name": "Target", "chain": "Target", "lat": 32.7636, "lon": -117.1498},
    {"name": "Trader Joe's", "chain": "Trader Joe's", "lat": 32.7524, "lon": -117.1985},
    {"name": "Smart & Final", "chain": "Smart & Final", "lat": 32.7205, "lon": -117.1489},
]


def identify_chain(store_name: str) -> str | None:
    lower = store_name.lower()
    for pattern, chain in CHAIN_PATTERNS.items():
        if pattern in lower:
            return chain
    return None


def fetch_stores() -> list[dict]:
    try:
        resp = requests.post(
            OVERPASS_URL,
            data={"data": OVERPASS_QUERY},
            timeout=40,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return []

    stores = []
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name", "").strip()
        if not name:
            continue
        chain = identify_chain(name)
        if element.get("type") == "way":
            center = element.get("center", {})
            lat = center.get("lat")
            lon = center.get("lon")
        else:
            lat = element.get("lat")
            lon = element.get("lon")
        stores.append({"name": name, "chain": chain, "lat": lat, "lon": lon})

    return stores


def get_stores() -> tuple[list[dict], bool]:
    """Return (stores, used_fallback)."""
    stores = fetch_stores()
    if stores:
        return stores, False
    return FALLBACK_STORES, True
