from __future__ import annotations

import zipfile

from backend.app.services.exporter import write_backup


def test_backup_generation(tmp_path) -> None:
    target = write_backup(tmp_path, {"inventory": [{"name": "apples"}]})
    assert target.exists()
    with zipfile.ZipFile(target) as archive:
        assert "manifest.json" in archive.namelist()

