import math
import tkinter as tk

TRANSPARENT = "#010203"
SIZE = 360
CENTER = SIZE // 2
INNER = 63
OUTER = 150
GAP = 3
POP = 7

DEFAULT_UI = {
    "dark": False,
    "bg": "#f4f2ec",
    "panel": "#ffffff",
    "text": "#1e1c18",
    "muted": "#7a7468",
    "border": "#bfb7a6",
    "field": "#ffffff",
    "select": "#e5dfd0",
    "off": "#c9c4b8",
}


def _rgb(color):
    value = str(color).lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        raise ValueError(color)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def contrast_text(color):
    try:
        r, g, b = _rgb(color)
        luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
        return "#141414" if luminance > 0.58 else "#ffffff"
    except Exception:
        return "#141414"


def shade(color, amount):
    try:
        r, g, b = _rgb(color)
    except Exception:
        return color
    if amount >= 0:
        r = r + (255 - r) * amount
        g = g + (255 - g) * amount
        b = b + (255 - b) * amount
    else:
        r = r * (1 + amount)
        g = g * (1 + amount)
        b = b * (1 + amount)
    return "#%02x%02x%02x" % (int(r), int(g), int(b))


class RadialMenu:
    def __init__(self, root):
        self.root = root
        self.window = None
        self.canvas = None
        self.pages = []
        self.page = 0
        self.hover = -1
        self.ui = dict(DEFAULT_UI)
        self.accent = "#ffd84d"

    def show(self, x, y, pages, palette=None, accent=None):
        self.hide()
        self.pages = pages
        self.page = 0
        self.hover = -1
        if palette:
            self.ui = dict(DEFAULT_UI)
            self.ui.update(palette)
        if accent:
            self.accent = accent
        self.window = tk.Toplevel(self.root)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass
        self.window.geometry(f"{SIZE}x{SIZE}+{x - CENTER}+{y - CENTER}")
        self.canvas = tk.Canvas(
            self.window, width=SIZE, height=SIZE, bg=TRANSPARENT,
            highlightthickness=0, bd=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Button-3>", lambda event: self.hide())
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda event: self._set_hover(-1))
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.window.bind("<KeyPress-Tab>", self._tab)
        self.window.bind("<KeyPress-Escape>", lambda event: self.hide())
        self.window.focus_set()
        self._draw()

    def hide(self):
        if self.window and self.window.winfo_exists():
            self.window.destroy()
        self.window = None
        self.canvas = None
        self.hover = -1

    def _wheel(self, event):
        self.page = (self.page + (1 if event.delta > 0 else -1)) % len(self.pages)
        self.hover = -1
        self._draw()

    def _tab(self, event):
        self.page = (self.page + 1) % len(self.pages)
        self.hover = -1
        self._draw()
        return "break"

    def _items(self, page=None):
        current = self.pages[self.page if page is None else page]
        items = current["items"] if isinstance(current, dict) else current
        return current, items

    def _index_at(self, x, y):
        dx = x - CENTER
        dy = y - CENTER
        distance = math.hypot(dx, dy)
        if distance < INNER or distance > OUTER + POP:
            return -1
        _, items = self._items()
        count = max(1, len(items))
        step = 360 / count
        angle = (math.degrees(math.atan2(dy, dx)) + 90) % 360
        index = int(((angle + step / 2) % 360) // step)
        return index % count

    def _set_hover(self, index):
        if index != self.hover:
            self.hover = index
            self._draw()

    def _motion(self, event):
        self._set_hover(self._index_at(event.x, event.y))

    def _draw(self):
        self.canvas.delete("all")
        current, items = self._items()
        count = max(1, len(items))
        step = 360 / count
        dark = bool(self.ui.get("dark"))
        for index, item in enumerate(items):
            center_tk = 90 - index * step
            start = center_tk - step / 2 + GAP / 2
            extent = step - GAP
            center_screen = math.radians(-90 + index * step)
            offset = POP if index == self.hover else 0
            ox = math.cos(center_screen) * offset
            oy = math.sin(center_screen) * offset
            fill = self.accent
            if index == self.hover:
                fill = shade(self.accent, 0.25 if dark else -0.16)
            self.canvas.create_arc(
                CENTER - OUTER + ox, CENTER - OUTER + oy,
                CENTER + OUTER + ox, CENTER + OUTER + oy,
                start=start, extent=extent, style="pieslice",
                fill=fill, outline=self.ui.get("border", "#201c12"),
                width=2, tags="wedge",
            )
            radius = (INNER + OUTER) / 2 + offset
            tx = CENTER + math.cos(center_screen) * radius
            ty = CENTER + math.sin(center_screen) * radius
            label = str(item.get("label", ""))[:14]
            self.canvas.create_text(
                tx, ty, text=label, font=("Segoe UI", 9, "bold"),
                fill=contrast_text(fill), tags="text",
            )
            caption = item.get("caption")
            if caption:
                self.canvas.create_text(
                    tx, ty + 12, text=str(caption)[:16], font=("Segoe UI", 7),
                    fill=contrast_text(fill), tags="text",
                )
        self.canvas.create_oval(
            CENTER - INNER, CENTER - INNER, CENTER + INNER, CENTER + INNER,
            fill=self.ui.get("panel", "#ffffff"),
            outline=self.ui.get("border", "#201c12"), width=2, tags="center",
        )
        title = current.get("title") if isinstance(current, dict) else None
        self.canvas.create_text(
            CENTER, CENTER - 10, text=title or f"Page {self.page + 1}",
            font=("Segoe UI", 9, "bold"),
            fill=self.ui.get("text", "#1e1c18"), tags="text",
        )
        self.canvas.create_text(
            CENTER, CENTER + 6, text="wheel / Tab", font=("Segoe UI", 7),
            fill=self.ui.get("muted", "#7a7468"), tags="text",
        )
        self.canvas.create_text(
            CENTER, CENTER + 19, text="center = close", font=("Segoe UI", 7),
            fill=self.ui.get("muted", "#7a7468"), tags="text",
        )

    def _click(self, event):
        index = self._index_at(event.x, event.y)
        if index < 0:
            self.hide()
            return
        _, items = self._items()
        action = items[index].get("action")
        self.hide()
        if callable(action):
            action()
