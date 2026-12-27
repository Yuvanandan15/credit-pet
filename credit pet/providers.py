import storage

DEFAULT_THEME = "octocat"
BUILTIN_KEYS = ("muse",)
BUILTIN_THEMES = {"muse": "ducky"}


def is_builtin(key):
    return key in BUILTIN_KEYS


def default_theme(key):
    return BUILTIN_THEMES.get(key, DEFAULT_THEME)


def load_state():
    return storage.load_state()


def save_state(state):
    return storage.save_state(state)


def providers(state=None):
    state = state if state is not None else load_state()
    return [dict(item) for item in state.get("ais", [])]


def provider(key, state=None):
    state = state if state is not None else load_state()
    for item in state.get("ais", []):
        if item["key"] == key:
            result = dict(item)
            result["theme"] = (state.get("assignments") or {}).get(key, default_theme(key))
            result["color"] = "#6b7280"
            return result
    if key == "muse":
        return {"key": "muse", "name": "Muse", "theme": default_theme(key), "color": "#6b7280"}
    return {"key": key or "", "name": "No AI", "theme": DEFAULT_THEME, "color": "#6b7280"}


def find_by_name(name, state=None):
    state = state if state is not None else load_state()
    target = str(name or "").strip().lower()
    for item in state.get("ais", []):
        if item["name"].lower() == target:
            return item
    return None


def active_key(state=None):
    state = state if state is not None else load_state()
    keys = [item["key"] for item in state.get("ais", [])]
    active = state.get("active")
    if active in keys:
        return active
    return keys[0] if keys else None


def is_enabled(key, state=None):
    state = state if state is not None else load_state()
    return bool((state.get("enabled") or {}).get(key, True))


def enabled_providers(state=None):
    state = state if state is not None else load_state()
    return [item for item in providers(state) if is_enabled(item["key"], state)]


def add_ai(name, theme=DEFAULT_THEME):
    clean = str(name or "").strip()
    if not clean:
        raise ValueError("Enter a name for the AI")
    if len(clean) > 28:
        raise ValueError("Keep the name to 28 characters or fewer")
    state = load_state()
    if find_by_name(clean, state):
        raise ValueError(f"An AI named {clean} already exists")
    existing = [item["key"] for item in state["ais"]]
    key = storage.make_key(clean, existing)
    state["ais"].append({"key": key, "name": clean})
    state.setdefault("assignments", {})[key] = theme if theme else DEFAULT_THEME
    state.setdefault("enabled", {})[key] = True
    state.setdefault("usage", {}).setdefault(key, {})
    if not state.get("active"):
        state["active"] = key
    save_state(state)
    return key


def rename_ai(key, new_name):
    if is_builtin(key):
        raise ValueError("Muse is built in and cannot be renamed")
    clean = str(new_name or "").strip()
    if not clean:
        raise ValueError("Enter a name for the AI")
    if len(clean) > 28:
        raise ValueError("Keep the name to 28 characters or fewer")
    state = load_state()
    target = next((item for item in state["ais"] if item["key"] == key), None)
    if not target:
        raise ValueError("That AI no longer exists")
    duplicate = find_by_name(clean, state)
    if duplicate and duplicate["key"] != key:
        raise ValueError(f"An AI named {clean} already exists")
    target["name"] = clean
    save_state(state)
    return clean


def remove_ai(key):
    if is_builtin(key):
        raise ValueError("Muse is built in and cannot be removed")
    state = load_state()
    state["ais"] = [item for item in state["ais"] if item["key"] != key]
    for bucket in ("usage", "assignments", "enabled"):
        (state.get(bucket) or {}).pop(key, None)
    if state.get("active") == key:
        remaining = [item["key"] for item in state["ais"]]
        state["active"] = remaining[0] if remaining else None
    save_state(state)


def set_active(key):
    state = load_state()
    if key not in {item["key"] for item in state["ais"]}:
        return False
    state["active"] = key
    save_state(state)
    return True


def set_enabled(key, value):
    state = load_state()
    if key not in {item["key"] for item in state["ais"]}:
        return
    state.setdefault("enabled", {})[key] = bool(value)
    save_state(state)


def assign(key, theme):
    state = load_state()
    if key not in {item["key"] for item in state["ais"]}:
        return
    state.setdefault("assignments", {})[key] = str(theme)
    save_state(state)


def assigned_theme(key, state=None):
    state = state if state is not None else load_state()
    return (state.get("assignments") or {}).get(key, default_theme(key))


def get_usage(key, state=None):
    state = state if state is not None else load_state()
    if not key:
        return {}
    return (state.get("usage") or {}).get(key) or {}


def set_usage(key, usage):
    state = load_state()
    if key not in {item["key"] for item in state["ais"]}:
        return
    state.setdefault("usage", {})[key] = usage
    save_state(state)


def clear_usage(key):
    state = load_state()
    (state.get("usage") or {}).pop(key, None)
    save_state(state)
