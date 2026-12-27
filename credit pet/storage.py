import json
import os
import re
import shutil
from pathlib import Path

APP_NAME = "Credit Pet"
APP_DIR = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "CreditPet"
LEGACY_DIR = APP_DIR.with_name("MusePet")
LEGACY_STATE_FILE = LEGACY_DIR / "ai.json"
LEGACY_MANUAL_FILE = LEGACY_DIR / "manual.json"
STATE_FILE = APP_DIR / "ai.json"
SETTINGS_FILE = APP_DIR / "settings.json"

BUILTIN_MUSE = {"key": "muse", "name": "Muse"}
DEFAULT_MUSE_THEME = "ducky"
DEFAULT_MUSE_USAGE = {
    "plan": "Free plan",
    "used": 100,
    "reset": "21 Dec",
    "topup": "7% used (925M tokens left)",
    "saved": "manual",
}

EMPTY_STATE = {
    "ais": [],
    "active": None,
    "usage": {},
    "assignments": {},
    "enabled": {},
}


def ensure_dirs():
    APP_DIR.mkdir(parents=True, exist_ok=True)


def _read_json(path, fallback):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else fallback
    except Exception:
        return fallback


def ensure_ready():
    ensure_dirs()
    if not SETTINGS_FILE.exists() and LEGACY_DIR.exists():
        legacy = LEGACY_DIR / "settings.json"
        if legacy.exists():
            try:
                shutil.copy2(legacy, SETTINGS_FILE)
            except Exception:
                pass
    if not STATE_FILE.exists():
        save_state(dict(EMPTY_STATE))


def legacy_muse_usage():
    merged = {}
    manual = _read_json(LEGACY_MANUAL_FILE, {})
    if isinstance(manual, dict) and manual.get("enabled") and isinstance(manual.get("usage"), dict):
        merged.update(manual["usage"])
    legacy = _read_json(LEGACY_STATE_FILE, {})
    if isinstance(legacy, dict) and isinstance(legacy.get("usage"), dict):
        usage = legacy["usage"].get("muse")
        if isinstance(usage, dict) and usage:
            merged.update(usage)
    return merged or dict(DEFAULT_MUSE_USAGE)


def make_key(name, existing=()):
    base = re.sub(r"[^a-z0-9]+", "-", str(name).strip().lower()).strip("-") or "ai"
    key = base
    counter = 2
    taken = set(existing)
    while key in taken:
        key = f"{base}-{counter}"
        counter += 1
    return key


def normalize_state(raw):
    raw = raw if isinstance(raw, dict) else {}
    raw_items = raw.get("ais") or []
    raw_had_muse = any(
        isinstance(item, dict) and str(item.get("key") or "").strip() == "muse"
        for item in raw_items
    )
    ais = [dict(BUILTIN_MUSE)]
    seen_keys = {"muse"}
    seen_names = {"muse"}
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()[:28]
        if not name:
            continue
        lowered = name.lower()
        if lowered in seen_names:
            continue
        key = str(item.get("key") or "").strip()
        if key == "muse":
            continue
        if not key or key in seen_keys:
            key = make_key(name, seen_keys)
        while key in seen_keys:
            key = f"{key}-2"
        seen_keys.add(key)
        seen_names.add(lowered)
        ais.append({"key": key, "name": name})

    keys = [item["key"] for item in ais]
    usage = dict(raw.get("usage")) if isinstance(raw.get("usage"), dict) else {}
    assignments = dict(raw.get("assignments")) if isinstance(raw.get("assignments"), dict) else {}
    enabled = dict(raw.get("enabled")) if isinstance(raw.get("enabled"), dict) else {}
    if not raw_had_muse:
        assignments.setdefault("muse", DEFAULT_MUSE_THEME)
        enabled.setdefault("muse", True)
    if not isinstance(usage.get("muse"), dict) or not usage.get("muse"):
        usage["muse"] = legacy_muse_usage()
    active = raw.get("active")
    if active not in keys:
        if keys:
            active = next((key for key in keys if bool(enabled.get(key, True))), keys[0])
        else:
            active = None
    return {
        "ais": ais,
        "active": active,
        "usage": {key: value for key, value in usage.items() if key in keys and isinstance(value, dict)},
        "assignments": {key: value for key, value in assignments.items() if key in keys and isinstance(value, str)},
        "enabled": {key: bool(value) for key, value in enabled.items() if key in keys},
    }


def load_state():
    raw = _read_json(STATE_FILE, None)
    data = raw if isinstance(raw, dict) else {}
    state = normalize_state(data)
    has_muse = any(
        isinstance(item, dict) and item.get("key") == "muse"
        for item in data.get("ais") or []
    )
    muse_usage = (data.get("usage") or {}).get("muse") if isinstance(data.get("usage"), dict) else None
    if raw is None or not has_muse or not muse_usage:
        try:
            save_state(state)
        except Exception:
            pass
    return state


def save_state(state):
    ensure_dirs()
    normalized = normalize_state(state)
    STATE_FILE.write_text(json.dumps(normalized, indent=2), encoding="utf-8")
    return normalized


def load_settings():
    data = _read_json(SETTINGS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_settings(data):
    ensure_dirs()
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
