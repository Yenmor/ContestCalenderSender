from __future__ import annotations

from pathlib import Path
import shutil

from .config import load_config
from .db import Store


def ensure_runtime(config_path: str | Path) -> Path:
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        template = _find_template(path)
        if template is None:
            raise FileNotFoundError("No config file or config template found")
        shutil.copyfile(template, path)
        print(f"[init] created config: {path}")

    Path("data").mkdir(parents=True, exist_ok=True)
    Path("secrets").mkdir(parents=True, exist_ok=True)

    config = load_config(path)
    Path(config.app.database_path).parent.mkdir(parents=True, exist_ok=True)
    Path(config.calendar.credentials_file).parent.mkdir(parents=True, exist_ok=True)
    Path(config.calendar.token_file).parent.mkdir(parents=True, exist_ok=True)

    store = Store(config.app.database_path)
    try:
        store.init()
    finally:
        store.close()

    return path


def _find_template(config_path: Path) -> Path | None:
    candidates = [
        config_path.with_name("config.example.json"),
        Path("config.example.json"),
        Path("config.json"),
        Path("/app/config.example.json"),
        Path("/app/config.json"),
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file() and candidate != config_path:
            return candidate
    return None
