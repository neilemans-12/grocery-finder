"""
Kroger Developer API client — covers Ralphs in San Diego.
Free tier: https://developer.kroger.com

Set credentials via environment variables or a .env-style config:
    export KROGER_CLIENT_ID=your_id
    export KROGER_CLIENT_SECRET=your_secret
"""

from __future__ import annotations
import os
import time
import requests

TOKEN_URL = "https://api.kroger.com/v1/connect/oauth2/token"
PRODUCTS_URL = "https://api.kroger.com/v1/products"
LOCATIONS_URL = "https://api.kroger.com/v1/locations"

_token_cache: dict = {}


def get_credentials() -> tuple[str, str] | tuple[None, None]:
    client_id = os.environ.get("KROGER_CLIENT_ID", "")
    client_secret = os.environ.get("KROGER_CLIENT_SECRET", "")
    if client_id and client_secret:
        return client_id, client_secret
    # Check ~/grocery_finder/.kroger_credentials
    creds_file = os.path.join(os.path.dirname(__file__), ".kroger_credentials")
    if os.path.exists(creds_file):
        for line in open(creds_file).read().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == "KROGER_CLIENT_ID":
                    client_id = v.strip()
                if k.strip() == "KROGER_CLIENT_SECRET":
                    client_secret = v.strip()
        if client_id and client_secret:
            return client_id, client_secret
    return None, None


def get_token(client_id: str, client_secret: str) -> str | None:
    now = time.time()
    if _token_cache.get("expires_at", 0) > now + 30:
        return _token_cache["token"]
    try:
        r = requests.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials", "scope": "product.compact"},
            auth=(client_id, client_secret),
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            _token_cache["token"] = data["access_token"]
            _token_cache["expires_at"] = now + data.get("expires_in", 1800)
            return _token_cache["token"]
    except Exception:
        pass
    return None


def get_ralphs_location_id(token: str, zip_code: str = "92101") -> str | None:
    """Return a San Diego Ralphs store location ID."""
    try:
        r = requests.get(
            LOCATIONS_URL,
            headers={"Authorization": f"Bearer {token}"},
            params={
                "filter.zipCode": zip_code,
                "filter.chain": "RALPHS",
                "filter.radiusInMiles": "20",
                "filter.limit": "1",
            },
            timeout=10,
        )
        if r.status_code == 200:
            locs = r.json().get("data", [])
            if locs:
                return locs[0]["locationId"]
    except Exception:
        pass
    return None


def search_products(token: str, location_id: str, term: str, limit: int = 20) -> list[dict]:
    try:
        r = requests.get(
            PRODUCTS_URL,
            headers={"Authorization": f"Bearer {token}"},
            params={
                "filter.term": term,
                "filter.locationId": location_id,
                "filter.limit": limit,
            },
            timeout=10,
        )
        if r.status_code == 200:
            return r.json().get("data", [])
    except Exception:
        pass
    return []


def scrape_ralphs(console=None) -> list[dict]:
    client_id, client_secret = get_credentials()
    if not client_id:
        return []

    token = get_token(client_id, client_secret)
    if not token:
        return []

    location_id = get_ralphs_location_id(token)
    if not location_id:
        return []

    products = search_products(token, location_id, "vegetarian sausage")
    results = []
    for p in products:
        desc = p.get("description", "")
        items = p.get("items", [{}])
        price_info = items[0].get("price", {}) if items else {}
        regular = price_info.get("regular")
        promo = price_info.get("promo")
        price = f"${promo:.2f}" if promo else (f"${regular:.2f}" if regular else "N/A")
        results.append({
            "store": "Ralphs",
            "name": desc,
            "price": price,
            "url": "https://www.ralphs.com/search?query=vegetarian+sausage",
        })
    return results
