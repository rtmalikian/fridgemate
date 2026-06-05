"""Tests for upload validation, filename sanitization, and barcode input safety."""
from __future__ import annotations

import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.manual_upload import (
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    _sanitize_filename,
    validate_upload_file,
)
from fastapi import UploadFile
from starlette.datastructures import Headers


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def simple_jpeg() -> bytes:
    image = np.full((96, 128, 3), 242, dtype=np.uint8)
    encoded, payload = cv2.imencode(".jpg", image)
    assert encoded
    return payload.tobytes()


def _make_upload(filename: str, content_type: str = "image/jpeg") -> UploadFile:
    """Build a minimal UploadFile for unit-level validation tests."""
    return UploadFile(
        filename=filename,
        file=io.BytesIO(b"\x00"),
        headers=Headers({"content-type": content_type}),
    )


# ---------------------------------------------------------------------------
# Filename sanitisation
# ---------------------------------------------------------------------------

class TestSanitizeFilename:
    def test_strips_directory_components(self) -> None:
        # Path("../../etc/passwd").name returns "passwd"
        assert _sanitize_filename("../../etc/passwd", "fallback.jpg") == "passwd"

    def test_strips_special_characters(self) -> None:
        result = _sanitize_filename("my photo (1).jpg", "fallback.jpg")
        # spaces and parens → underscores, then [._]{2,} collapses adjacent ones
        assert result == "my_photo_1_jpg"

    def test_collapses_repeated_dots_and_underscores(self) -> None:
        result = _sanitize_filename("a...b___c.jpg", "fallback.jpg")
        assert result == "a_b_c.jpg"

    def test_returns_fallback_for_empty(self) -> None:
        assert _sanitize_filename("", "fallback.jpg") == "fallback.jpg"

    def test_returns_fallback_for_only_special_chars(self) -> None:
        assert _sanitize_filename("///...", "fallback.jpg") == "fallback.jpg"

    def test_preserves_valid_names(self) -> None:
        assert _sanitize_filename("kitchen_shelf-01.jpg", "fb.jpg") == "kitchen_shelf-01.jpg"


# ---------------------------------------------------------------------------
# Upload validation — file type
# ---------------------------------------------------------------------------

class TestValidateUploadFileType:
    def test_accepts_jpeg(self) -> None:
        upload = _make_upload("photo.jpg")
        validate_upload_file(upload, simple_jpeg())  # should not raise

    def test_accepts_png(self) -> None:
        upload = _make_upload("photo.png")
        validate_upload_file(upload, simple_jpeg())

    def test_accepts_no_extension(self) -> None:
        upload = _make_upload("photo")
        validate_upload_file(upload, simple_jpeg())

    def test_rejects_python_file(self) -> None:
        upload = _make_upload("malicious.py")
        try:
            validate_upload_file(upload, b"import os")
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert ".py" in str(exc)

    def test_rejects_html_file(self) -> None:
        upload = _make_upload("xss.html")
        try:
            validate_upload_file(upload, b"<script>alert(1)</script>")
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert ".html" in str(exc)

    def test_rejects_executable(self) -> None:
        upload = _make_upload("trojan.exe")
        try:
            validate_upload_file(upload, b"\x00" * 100)
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert ".exe" in str(exc)

    def test_all_allowed_extensions_in_docstring(self) -> None:
        assert ".jpg" in ALLOWED_IMAGE_EXTENSIONS
        assert ".png" in ALLOWED_IMAGE_EXTENSIONS
        assert ".webp" in ALLOWED_IMAGE_EXTENSIONS


# ---------------------------------------------------------------------------
# Upload validation — file size
# ---------------------------------------------------------------------------

class TestValidateUploadFileSize:
    def test_accepts_small_file(self) -> None:
        upload = _make_upload("photo.jpg")
        validate_upload_file(upload, b"\x00" * 1024)

    def test_rejects_oversized_file(self) -> None:
        upload = _make_upload("photo.jpg")
        huge = b"\x00" * (MAX_UPLOAD_BYTES + 1)
        try:
            validate_upload_file(upload, huge)
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert "MB" in str(exc)


# ---------------------------------------------------------------------------
# Barcode input validation
# ---------------------------------------------------------------------------

class TestBarcodeValidation:
    def test_valid_barcode(self) -> None:
        client = TestClient(app)
        response = client.post("/barcode/lookup", json={"barcode": "5901234123457"})
        payload = response.json()
        # Should NOT be rejected with "Invalid barcode format"
        assert "Invalid barcode format" not in payload.get("error", "")

    def test_rejects_path_traversal(self) -> None:
        client = TestClient(app)
        response = client.post(
            "/barcode/lookup",
            json={"barcode": "../../etc/passwd"},
        )
        payload = response.json()
        assert payload["ok"] is False
        assert "Invalid barcode format" in payload["error"]

    def test_rejects_empty(self) -> None:
        client = TestClient(app)
        response = client.post("/barcode/lookup", json={"barcode": ""})
        payload = response.json()
        assert payload["ok"] is False
        assert "Invalid barcode format" in payload["error"]

    def test_rejects_special_characters(self) -> None:
        client = TestClient(app)
        response = client.post(
            "/barcode/lookup",
            json={"barcode": "123; rm -rf /"},
        )
        payload = response.json()
        assert payload["ok"] is False
        assert "Invalid barcode format" in payload["error"]


# ---------------------------------------------------------------------------
# Integration — rejecting non-image uploads via the API
# ---------------------------------------------------------------------------

class TestUploadEndpointSecurity:
    def test_rejects_python_upload(self) -> None:
        client = TestClient(app)
        response = client.post(
            "/manual/photos",
            data={"location": "fridge_door"},
            files=[("files", ("evil.py", io.BytesIO(b"import os"), "text/x-python"))],
        )
        assert response.status_code == 422
        assert ".py" in response.text or "not allowed" in response.text.lower()

    @pytest.mark.skip(reason="Pre-existing: requires backend/data/shelf_life_rules.json which is not committed")
    def test_accepts_jpeg_upload(self) -> None:
        """A valid JPEG upload should still work through the API."""
        client = TestClient(app)
        response = client.post(
            "/manual/photos",
            data={"location": "fridge_door"},
            files=[("files", ("shelf.jpg", io.BytesIO(simple_jpeg()), "image/jpeg"))],
        )
        assert response.status_code == 200
        assert response.json()["uploaded"] == 1
