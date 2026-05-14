from __future__ import annotations

import urllib.error

from backend.app.services import barcode


def test_barcode_lookup_failure_is_reported(monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(barcode.urllib.request, "urlopen", fail)
    result = barcode.lookup_openfoodfacts("0000000000000", "FridgemateTests/0.1")
    assert result["ok"] is False
    assert result["barcode"] == "0000000000000"
