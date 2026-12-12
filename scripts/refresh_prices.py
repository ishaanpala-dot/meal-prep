#!/usr/bin/env python3
"""Best-effort live price refresh for the existing meal-prep prices.json.

Uses publicly exposed retailer search endpoints. No AI, paid API, token, or
third-party hosted scraper. A retailer can block/change its endpoint; in that
case the run fails safely and the workflow preserves the last successful prices.
"""
import json, os, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
PRICE_FILE = ROOT / "prices.json"
CONFIG_FILE = ROOT / "scripts" / "products.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-AU,en;q=0.9",
}
TIMEOUT = 25

def load_json(url, params=None):
    response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()

def flatten_products(obj):
    """Recursively find product-like objects across retailer response shapes."""
    found = []
    if isinstance(obj, dict):
        name = obj.get("name") or obj.get("productName") or obj.get("displayName") or obj.get("title")
        price = obj.get("price") or obj.get("salePrice") or obj.get("currentPrice")
        pricing = obj.get("pricing") or obj.get("Price") or {}
        if isinstance(pricing, dict):
            price = price or pricing.get("price") or pricing.get("salePrice") or pricing.get("now")
        if isinstance(price, dict):
            price = price.get("amount") or price.get("value")
        if name and price is not None:
            try:
                val = float(str(price).replace("$","").replace(",",""))
                if 0 < val < 500:
                    found.append({"name": str(name), "price": val, "raw": obj})
            except (ValueError, TypeError):
                pass
        for v in obj.values():
            found.extend(flatten_products(v))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(flatten_products(v))
    return found

def retailer_search(store, query):
    if store == "w":
        # Woolworths public storefront search API. Request params have varied;
        # use the commonly exposed search parameter and parse response flexibly.
        return load_json("https://www.woolworths.com.au/apis/ui/Search/products",
                         {"search": query, "pageNumber": 1, "pageSize": 24})
    if store == "c":
        return load_json("https://www.coles.com.au/api/products/v2/search",
                         {"query": query, "page": 1, "pageSize": 24})
    raise ValueError(store)

def score(product, cfg):
    text = product["name"].lower()
    terms = [t.lower() for t in cfg.get("terms", [])]
    points = sum(3 if t in text else 0 for t in terms)
    hint = cfg.get("size_hint","").lower().replace(" ","")
    if hint and hint in text.replace(" ",""):
        points += 4
    # Penalise obviously mismatched pack sizes/variants when exact hints absent.
    if any(x in text for x in ("family pack", "bulk pack")) and "large" not in cfg.get("query","").lower():
        points -= 1
    return points

def choose(products, cfg):
    if not products:
        return None
    ranked = sorted(products, key=lambda p: score(p,cfg), reverse=True)
    # Don't accept weak or unrelated search results as valid price updates.
    if score(ranked[0],cfg) < 3:
        return None
    return ranked[0]

def main():
    old = json.loads(PRICE_FILE.read_text(encoding="utf-8"))
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))["items"]
    updated = json.loads(json.dumps(old))
    errors, successful_stores = [], 0
    store_updates = {}

    for store, label in (("c","Coles"),("w","Woolworths")):
        store_success = 0
        candidate_updates = {}
        for item_id, item_cfg in cfg.items():
            try:
                response = retailer_search(store, item_cfg["query"])
                products = flatten_products(response)
                best = choose(products, item_cfg)
                if not best:
                    errors.append(f"{label}: no confident product match for {item_id}")
                    continue
                candidate_updates[item_id] = {
                    "price": round(best["price"], 2),
                    "name": best["name"]
                }
                store_success += 1
                time.sleep(0.25)
            except requests.exceptions.HTTPError as exc:
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                errors.append(f"{label} {item_id}: {type(exc).__name__}: {exc}")
                # A 403 is an access block, not a bad product query. Stop
                # retrying the same blocked endpoint for every remaining item.
                if status_code == 403:
                    errors.append(f"{label}: HTTP 403 access block detected; stopped this retailer's batch early.")
                    print(f"{label}: HTTP 403 access block. Stopping this retailer's batch; saved prices will be kept.")
                    break
            except Exception as exc:
                errors.append(f"{label} {item_id}: {type(exc).__name__}: {exc}")
        print(f"{label}: {store_success}/{len(cfg)} item lookups succeeded")
        # Only accept a retailer's batch if enough products matched confidently.
        # A failed retailer never prevents the other retailer from refreshing.
        if store_success >= max(4, int(len(cfg)*0.5)):
            successful_stores += 1
            store_updates[store] = candidate_updates
        else:
            errors.append(f"{label}: retailer refresh did not meet the minimum match threshold; previous {label} prices retained.")

    # At least one retailer must have a meaningful successful batch.
    if successful_stores < 1:
        raise RuntimeError("Neither retailer returned enough reliable product matches. Previous prices left untouched. " +
                           " | ".join(errors[:12]))

    for store, updates in store_updates.items():
        for item_id, item_data in updates.items():
            updated["items"].setdefault(item_id, {})
            updated["items"][item_id][store] = item_data["price"]
            previous_desc = updated["items"][item_id].get("desc", "")
            updated["items"][item_id]["desc"] = (previous_desc + f" | {store}: {item_data['name']}")[:500]

    updated["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated["last_successful_refresh"] = updated["updated"]
    updated["status"] = "live" if successful_stores == 2 else "partial"
    if successful_stores == 2:
        updated["note"] = "Both Coles and Woolworths price batches refreshed. Product matches are best-effort; check descriptions for item/pack match."
    else:
        failed = "Woolworths" if "w" not in store_updates else "Coles"
        updated["note"] = f"{', '.join('Coles' if k == 'c' else 'Woolworths' for k in store_updates)} refreshed successfully; {failed} could not be refreshed, so its previous prices were retained."
    updated["refresh_errors"] = errors[:30]
    PRICE_FILE.write_text(json.dumps(updated, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(f"Updated prices.json at {updated['updated']}")

if __name__ == "__main__":
    main()
