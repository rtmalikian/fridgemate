from __future__ import annotations

import json
import zipfile
from datetime import datetime
from pathlib import Path


def write_backup(data_dir: Path, payload: dict[str, object]) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / f"fridgemate_backup_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.zip"
    manifest = json.dumps(payload, indent=2, sort_keys=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", manifest)
    return target

