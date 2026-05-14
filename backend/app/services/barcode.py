from __future__ import annotations

import json
import urllib.error
import urllib.request


def lookup_openfoodfacts(barcode: str, user_agent: str) -> dict[str, object]:
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"ok": False, "barcode": barcode, "error": str(exc)}

    if payload.get("status") != 1:
        return {"ok": False, "barcode": barcode, "error": "Product not found."}
    product = payload.get("product", {})
    return {
        "ok": True,
        "barcode": barcode,
        "name": product.get("product_name") or product.get("generic_name") or "Unknown packaged food",
        "brands": product.get("brands"),
        "categories": product.get("categories"),
        "image_url": product.get("image_front_url"),
    }

