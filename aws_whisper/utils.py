import json
import os
from pathlib import Path


APP_DIR = Path(os.path.expanduser("~")) / ".aws-whisper"
CONFIG_PATH = APP_DIR / "config.json"


def ensure_app_dir() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def write_json(path: Path, data: dict) -> None:
    try:
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 6:
        return "*" * len(value)
    return value[:3] + "***" + value[-3:]


def format_error(e: Exception) -> str:
    try:
        name = type(e).__name__
        msg = str(e)
        return f"{name}: {msg}" if msg else name
    except Exception:
        return "Error"

