import re
import tkinter as tk

TRANSPARENT = "#010203"
DEFAULT_ACCENT = "#ffd84d"
APPEARANCE_MODES = ("light", "dark", "system")


def safe_color(value, fallback=DEFAULT_ACCENT):
    text = str(value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", text):
        text = "#" + "".join(ch * 2 for ch in text[1:])
    if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        return text.lower()
    return fallback


def _luma(color):
    r, g, b = (int(color[index:index + 2], 16) for index in (1, 3, 5))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def readable_accent(color, dark, fallback=DEFAULT_ACCENT):
    value = safe_color(color, fallback)
    luma = _luma(value)
    red, green, blue = (int(value[index:index + 2], 16) for index in (1, 3, 5))
    if dark:
        target = 0.62
        if luma >= target:
            return value
        amount = min(1.0, (target - luma) / max(1e-6, 1.0 - luma))
        red += (255 - red) * amount
        green += (255 - green) * amount
        blue += (255 - blue) * amount
    else:
        target = 0.14
        if luma <= target:
            return value
        factor = target / max(luma, 1e-6)
        red *= factor
        green *= factor
        blue *= factor
    return "#%02x%02x%02x" % (int(red), int(green), int(blue))


def enable_dpi_awareness():
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def system_is_dark():
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return value == 0
    except Exception:
        return False


def make_ui(dark):
    if dark:
        return {
            "dark": True, "bg": "#15171c", "panel": "#20242c",
            "text": "#f2f2f2", "muted": "#9aa0aa", "border": "#3c424d",
            "field": "#1a1d24", "select": "#343b47", "off": "#59616e",
        }
    return {
        "dark": False, "bg": "#f4f2ec", "panel": "#ffffff",
        "text": "#1e1c18", "muted": "#7a7468", "border": "#cfc8b8",
        "field": "#ffffff", "select": "#e5dfd0", "off": "#c9c4b8",
    }


def format_number(value):
    try:
        number = float(value)
    except Exception:
        return str(value)
    if number == int(number):
        return str(int(number))
    return f"{number:.1f}".rstrip("0").rstrip(".")


class ToggleSwitch(tk.Canvas):
    def __init__(
        self, master, value=False, command=None, accent=DEFAULT_ACCENT,
        off="#c9c4b8", muted="#7a7468",
    ):
        super().__init__(
            master, width=54, height=34, highlightthickness=0,
            bg=master.cget("bg"), bd=0,
        )
        self.value = bool(value)
        self.command = command
        self.accent = accent
        self.off = off
        self.muted = muted
        self.bind("<Button-1>", self._toggle)
        self.draw()

    def draw(self):
        self.delete("all")
        color = self.accent if self.value else self.off
        knob = 39 if self.value else 15
        self.create_rectangle(9, 4, 45, 22, fill=color, outline="")
        self.create_oval(5, 4, 25, 22, fill=color, outline="")
        self.create_oval(29, 4, 49, 22, fill=color, outline="")
        self.create_oval(knob - 8, 4, knob + 8, 22, fill="white", outline=self.muted)
        if self.value:
            dark_bg = _luma(safe_color(self.cget("bg"), "#ffffff")) < 0.5
            label_color = readable_accent(self.accent, dark_bg)
        else:
            label_color = self.muted
        self.create_text(
            27, 28, text="ON" if self.value else "OFF",
            font=("Segoe UI", 7, "bold"), fill=label_color,
        )

    def set(self, value):
        self.value = bool(value)
        self.draw()

    def _toggle(self, event):
        self.set(not self.value)
        if self.command:
            self.command(self.value)
