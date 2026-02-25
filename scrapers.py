"""
Scraper implementations per chain.

Strategy per store:
  Whole Foods  — extract __NEXT_DATA__.props.pageProps.productsInfo (Next.js SSR, no bot block)
  Smart&Final  — extract __PRELOADED_STATE__.search.products.searchResults (Redux, ?q= param)
  Sprouts      — Instacart-powered; CSS card scrape after domcontentloaded
  Ralphs       — Kroger platform; CSS card scrape
  Vons/Albertsons — Imperva-blocked; attempt CSS, expect failure
  Trader Joe's — Akamai-blocked; attempt CSS, expect failure
  Walmart/Target — heavy bot detection; attempt CSS, expect failure
"""

import os
import time
import json
from playwright.sync_api import sync_playwright, Page, TimeoutError as PWTimeout

# When bundled by PyInstaller, Playwright looks for browsers inside the temp
# extraction dir. Override to the user's real Playwright browser cache instead.
os.environ.setdefault(
    "PLAYWRIGHT_BROWSERS_PATH",
    os.path.expanduser("~/Library/Caches/ms-playwright"),
)

SEARCH_TERM = "vegetarian sausage"
KEYWORDS = {"sausage", "brat", "chorizo", "bratwurst", "wurst"}

# A product is kept only if it has at least one VEG marker OR has no MEAT keyword.
# If it has a MEAT keyword and no VEG marker it is excluded.
VEG_MARKERS = {
    "vegetarian", "vegan", "plant-based", "plant based", "meatless",
    "soy", "soyrizo", "tofu", "seitan", "beyond", "field roast",
    "impossible", "tempeh", "grain meat", "veggie",
}
MEAT_KEYWORDS = {"pork", "chicken", "beef", "turkey", "lamb", "bacon", "ham"}

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/121.0.0.0 Safari/537.36"
)


# ---------------------------------------------------------------------------
# Chain configuration
# ---------------------------------------------------------------------------

CHAIN_SCRAPERS: dict[str, dict] = {
    "Whole Foods": {
        "method": "next_data",
        "url": "https://www.wholefoodsmarket.com/grocery/search?k=vegetarian+sausage",
        # path into __NEXT_DATA__ → list of product dicts
        "products_path": ["props", "pageProps", "productsInfo"],
        "name_field": "name",
        "price_path": ["offerDetails", "price", "priceAmount"],
        "currency": "$",
    },
    "Sprouts": {
        "method": "css",
        "url": "https://shop.sprouts.com/search?search=vegetarian+sausage",
        "wait_for": ["[data-testid^='item_list_item']"],
        "product_sel": ["[data-testid^='item_list_item']"],
        "name_sel": ["[aria-label*='product card']", "h3", "h2"],
        "price_sel": ["[aria-label*='Current price']", "[aria-label*='price']"],
    },
    "Ralphs": {
        "method": "css",
        "url": "https://www.ralphs.com/search?query=vegetarian+sausage&searchType=natural",
        "wait_for": ["[data-testid='product-card-wrapper']", ".ProductCard", ".AutoGrid-cell"],
        "product_sel": ["[data-testid='product-card-wrapper']", ".ProductCard"],
        "name_sel": ["[data-testid='cart-page-item-description']", ".ProductDescription", "h2", "h3"],
        "price_sel": ["[data-testid='cart-page-item-price']", ".ProductPrice", ".kds-Price-promotional"],
    },
    "Vons": {
        "method": "css",
        "url": "https://www.vons.com/shop/search-results.html?q=vegetarian+sausage",
        "wait_for": ["[data-testid='product-card-wrapper']", ".ProductCard"],
        "product_sel": ["[data-testid='product-card-wrapper']", ".ProductCard"],
        "name_sel": ["[data-testid='cart-page-item-description']", ".ProductDescription", "h2"],
        "price_sel": ["[data-testid='cart-page-item-price']", ".ProductPrice"],
    },
    "Albertsons": {
        "method": "css",
        "url": "https://www.albertsons.com/shop/search-results.html?q=vegetarian+sausage",
        "wait_for": ["[data-testid='product-card-wrapper']", ".ProductCard"],
        "product_sel": ["[data-testid='product-card-wrapper']", ".ProductCard"],
        "name_sel": ["[data-testid='cart-page-item-description']", ".ProductDescription", "h2"],
        "price_sel": ["[data-testid='cart-page-item-price']", ".ProductPrice"],
    },
    "Walmart": {
        "method": "css",
        "url": "https://www.walmart.com/search?q=vegetarian+sausage",
        "wait_for": ["[data-automation-id='product-title']", "[data-testid='list-view']"],
        "product_sel": ["[data-item-id]", "[data-testid='item-stack']"],
        "name_sel": ["[data-automation-id='product-title']", ".w_V_DM"],
        "price_sel": ["[data-automation-id='product-price']", "[aria-label*='current price']"],
    },
    "Target": {
        "method": "css",
        "url": "https://www.target.com/s?searchTerm=vegetarian+sausage",
        "wait_for": ["[data-test='product-details']", "[data-test='product-list']"],
        "product_sel": ["[data-test='product-details']"],
        "name_sel": ["[data-test='product-title']", "h3"],
        "price_sel": ["[data-test='current-price']"],
    },
    "Trader Joe's": {
        "method": "css",
        "url": "https://www.traderjoes.com/home/search#q=vegetarian%20sausage&t=coveo-search-results",
        "wait_for": ["[class*='SearchResultCard']", "[class*='searchResult']"],
        "product_sel": ["[class*='SearchResultCard']"],
        "name_sel": ["[class*='searchResultCard__title']", "h3"],
        "price_sel": ["[class*='searchResultCard__price']", ".price"],
    },
    "Smart & Final": {
        "method": "css",
        "url": "https://www.smartandfinal.com/search?q=vegetarian+sausage",
        "wait_for": ["[class*='ProductCard']", "[class*='product-card']", "main"],
        "product_sel": ["[class*='ProductCard']", "[class*='product-card']"],
        "name_sel": ["[class*='ProductCard__name']", "[class*='product-name']", "h2", "h3"],
        "price_sel": ["[class*='ProductCard__price']", "[class*='product-price']", ".price"],
    },
    "Stater Bros.": {
        "method": "css",
        "url": "https://www.staterbros.com/search?q=vegetarian+sausage",
        "wait_for": ["[class*='product-card']", "[class*='ProductCard']"],
        "product_sel": ["[class*='product-card']", "[class*='ProductCard']"],
        "name_sel": ["[class*='product-name']", "h2", "h3"],
        "price_sel": ["[class*='product-price']", ".price"],
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _name_is_relevant(name: str) -> bool:
    lower = name.lower()
    return any(kw in lower for kw in KEYWORDS)


def _is_vegetarian(name: str) -> bool:
    """Return False if the product contains animal-meat keywords without any veg marker."""
    lower = name.lower()
    has_veg = any(marker in lower for marker in VEG_MARKERS)
    has_meat = any(kw in lower for kw in MEAT_KEYWORDS)
    if has_meat and not has_veg:
        return False
    return True


def _nested_get(obj, path: list):
    for key in path:
        if isinstance(obj, dict):
            obj = obj.get(key)
        elif isinstance(obj, list) and isinstance(key, int):
            obj = obj[key] if key < len(obj) else None
        else:
            return None
        if obj is None:
            return None
    return obj


def _try_wait(page: Page, selectors: list[str], timeout: int = 8000) -> bool:
    for sel in selectors:
        try:
            page.wait_for_selector(sel, timeout=timeout)
            return True
        except PWTimeout:
            continue
    return False


def _first_text(element, selectors: list[str]) -> str:
    # Try CSS child selectors first
    for sel in selectors:
        try:
            el = element.query_selector(sel)
            if el:
                text = el.inner_text().strip()
                if text:
                    return text
        except Exception:
            continue
    # Fall back to aria-label of the element itself
    try:
        label = element.get_attribute("aria-label") or ""
        if label:
            return label.strip()
    except Exception:
        pass
    return ""


def _find_cards(page: Page, selectors: list[str]):
    for sel in selectors:
        try:
            cards = page.query_selector_all(sel)
            if cards:
                return cards
        except Exception:
            continue
    return []


def _make_context(playwright):
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=USER_AGENT,
        viewport={"width": 1280, "height": 800},
        locale="en-US",
    )
    return browser, context


# ---------------------------------------------------------------------------
# Scrapers
# ---------------------------------------------------------------------------

def _scrape_next_data(chain_name: str, config: dict, playwright) -> list[dict]:
    """Extract products from window.__NEXT_DATA__ (Whole Foods / Next.js)."""
    browser, ctx = _make_context(playwright)
    try:
        page = ctx.new_page()
        try:
            page.goto(config["url"], timeout=25000, wait_until="domcontentloaded")
        except Exception:
            return []
        time.sleep(5)

        raw = page.evaluate("typeof window.__NEXT_DATA__ !== 'undefined' ? JSON.stringify(window.__NEXT_DATA__) : null")
        if not raw:
            return []

        data = json.loads(raw)
        products_list = _nested_get(data, config["products_path"])
        if not isinstance(products_list, list):
            return []

        results = []
        for item in products_list:
            name = item.get(config["name_field"], "")
            if not name or not _name_is_relevant(name) or not _is_vegetarian(name):
                continue
            price_val = _nested_get(item, config["price_path"])
            if price_val is not None:
                price = f"{config.get('currency', '')}{ price_val:.2f}"
            else:
                price = "N/A"
            results.append({"store": chain_name, "name": name, "price": price, "url": config["url"]})
            if len(results) >= 12:
                break

        return results

    except Exception:
        return []
    finally:
        browser.close()


def _scrape_css(chain_name: str, config: dict, playwright) -> list[dict]:
    """Generic CSS-selector scrape (fallback for most chains)."""
    browser, ctx = _make_context(playwright)
    try:
        page = ctx.new_page()
        try:
            page.goto(config["url"], timeout=20000, wait_until="domcontentloaded")
        except Exception:
            return []

        _try_wait(page, config.get("wait_for", []), timeout=8000)
        time.sleep(2)

        cards = _find_cards(page, config.get("product_sel", []))
        results = []
        for card in cards[:20]:
            name = _first_text(card, config.get("name_sel", []))
            if not name:
                # last resort: grab full card text and see if it mentions a keyword
                full = card.inner_text().strip()
                if _name_is_relevant(full):
                    name = full.split("\n")[0][:120]
                else:
                    continue
            if not _name_is_relevant(name) or not _is_vegetarian(name):
                continue
            price = _first_text(card, config.get("price_sel", []))
            results.append({"store": chain_name, "name": name, "price": price or "N/A", "url": config["url"]})
            if len(results) >= 12:
                break

        return results

    except Exception:
        return []
    finally:
        browser.close()


def scrape_chain(chain_name: str, config: dict, playwright) -> list[dict]:
    method = config.get("method", "css")
    if method == "next_data":
        return _scrape_next_data(chain_name, config, playwright)
    return _scrape_css(chain_name, config, playwright)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def check_all_chains(discovered_chains: set[str], console) -> list[dict]:
    all_products = []

    # Confirmed-working chains first, then the rest alphabetically
    PRIORITY = ["Whole Foods", "Sprouts"]
    ordered = PRIORITY + sorted(
        [c for c in CHAIN_SCRAPERS if c not in PRIORITY],
        key=lambda c: (0 if c in discovered_chains else 1, c),
    )

    # Ralphs via Kroger API (if credentials configured)
    from kroger_api import scrape_ralphs, get_credentials
    client_id, _ = get_credentials()
    if client_id:
        console.print(f"  [cyan]→[/cyan] Checking [bold]Ralphs[/bold] (Kroger API)...", end=" ")
        ralphs = scrape_ralphs(console)
        if ralphs:
            console.print(f"[green]{len(ralphs)} found[/green]")
            all_products.extend(ralphs)
        else:
            console.print("[yellow]None found[/yellow]")
        time.sleep(1)
    else:
        console.print(
            "  [dim]Ralphs: skipped — add KROGER_CLIENT_ID/SECRET to enable "
            "(free at developer.kroger.com)[/dim]"
        )

    with sync_playwright() as pw:
        for chain in ordered:
            config = CHAIN_SCRAPERS[chain]
            console.print(f"  [cyan]→[/cyan] Checking [bold]{chain}[/bold]...", end=" ")
            products = scrape_chain(chain, config, pw)
            if products:
                console.print(f"[green]{len(products)} found[/green]")
                all_products.extend(products)
            else:
                console.print("[yellow]None found or blocked[/yellow]")
            time.sleep(1)

    return all_products
