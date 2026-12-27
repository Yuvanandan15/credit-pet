import datetime

LABELS = {
    "auto": "Auto detect",
    "none": "None",
    "christmas": "Christmas",
    "new_year": "New Year",
    "valentine": "Valentine's Day",
    "halloween": "Halloween",
    "spring": "Spring",
    "summer": "Summer",
    "autumn": "Autumn",
    "winter": "Winter",
    "night": "Night",
    "weekend": "Weekend",
}

ORDER = (
    "auto", "none", "christmas", "new_year", "valentine", "halloween",
    "spring", "summer", "autumn", "winter", "night", "weekend",
)

ACCESSORIES = {
    "christmas": "santa",
    "new_year": "party",
    "valentine": "hearts",
    "halloween": "witch",
    "spring": "flower",
    "summer": "sunhat",
    "autumn": "leaf",
    "winter": "beanie",
    "night": "nightcap",
    "weekend": "shades",
}

PALETTE_OVERRIDES = {
    "christmas": {
        "accent": "#dc2626", "warm": "#f59e0b", "pink": "#fb7185",
        "deep": "#7f1d1d", "light": "#fff7ed",
    },
    "new_year": {
        "accent": "#f59e0b", "warm": "#fde047", "pink": "#f472b6",
        "deep": "#1e1b4b", "light": "#fefce8",
    },
    "valentine": {
        "accent": "#f472b6", "warm": "#fda4af", "pink": "#fb7185",
        "deep": "#831843", "light": "#fff1f2",
    },
    "halloween": {
        "accent": "#f97316", "warm": "#fb923c", "pink": "#c084fc",
        "deep": "#3b0764", "light": "#fff7ed",
    },
    "spring": {
        "accent": "#34d399", "warm": "#fbbf24", "pink": "#f9a8d4",
        "deep": "#166534", "light": "#f0fdf4",
    },
    "summer": {
        "accent": "#f97316", "warm": "#facc15", "pink": "#fb7185",
        "deep": "#0e7490", "light": "#fef9c3",
    },
    "autumn": {
        "accent": "#d97706", "warm": "#f59e0b", "pink": "#fb7185",
        "deep": "#7c2d12", "light": "#fffbeb",
    },
    "winter": {
        "accent": "#60a5fa", "warm": "#e0f2fe", "pink": "#fbcfe8",
        "deep": "#1e3a8a", "light": "#eff6ff",
    },
    "night": {
        "accent": "#818cf8", "warm": "#fde68a", "pink": "#c4b5fd",
        "deep": "#1e1b4b", "light": "#e0e7ff",
    },
    "weekend": {
        "warm": "#fbbf24", "pink": "#fb7185",
    },
}


def normalize(pref):
    value = str(pref or "auto").strip().lower()
    return value if value in ORDER else "auto"


def detect(now=None):
    now = now or datetime.datetime.now()
    month, day, hour = now.month, now.day, now.hour
    if month == 12 and day in (24, 25, 26):
        return "christmas"
    if (month == 12 and day == 31) or (month == 1 and day == 1):
        return "new_year"
    if month == 2 and day in (13, 14):
        return "valentine"
    if month == 10 and day in (30, 31):
        return "halloween"
    if hour >= 22 or hour < 6:
        return "night"
    if now.weekday() >= 5:
        return "weekend"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    if month in (9, 10, 11):
        return "autumn"
    return "winter"


def resolve(pref, now=None):
    key = normalize(pref)
    if key == "auto":
        return detect(now)
    if key == "none":
        return "none"
    return key


def accessory_for(key):
    return ACCESSORIES.get(str(key or "").lower())


def palette_overrides(key):
    return dict(PALETTE_OVERRIDES.get(str(key or "").lower(), {}))


def label(key):
    return LABELS.get(str(key or "").lower(), str(key or "").title())
