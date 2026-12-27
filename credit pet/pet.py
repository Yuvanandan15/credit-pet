import datetime
import json
import math
import random
import re
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

import occasions
import pet3d
import pixelfont
import providers
import radial
import storage
import tray
from pet_models import EXPRESSIONS, SHAPES, STYLE_DEFAULTS
from pet_ui import (
    APPEARANCE_MODES, DEFAULT_ACCENT, TRANSPARENT, ToggleSwitch,
    enable_dpi_awareness, format_number, make_ui, readable_accent, safe_color,
    system_is_dark,
)

WIN_W, WIN_H = 280, 256
PET_W, PET_H = 224, 192
PET_Y = 42
TICK_MS = 50
CLICK_DELAY_MS = 230
SLEEP_AFTER = 26.0
SPEED_CAP = 8

if getattr(sys, "frozen", False):
    BASE_DIR = Path(getattr(sys, "_MEIPASS"))
    OUT_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent
    OUT_DIR = BASE_DIR


def clamp(value, low, high):
    return max(low, min(high, value))


def format_left_line(text):
    value = str(text).upper()
    match = re.search(r"(\$?[\d.]+[KMB]?)\s*(?:TOKENS?\s*)?LEFT", value)
    if match:
        return f"{match.group(1)} LEFT"
    match = re.search(r"([\d.]+)%\s*USED", value)
    if match and "EXTRA" in value:
        try:
            return f"EXTRA {format_number(100 - float(match.group(1)))}% LEFT"
        except Exception:
            pass
    if re.fullmatch(r"\$?[\d.]+[KMB]?", value):
        return f"{value} LEFT"
    return value[:18]


def paint_rgba_on(background_rgb, image):
    base = Image.new("RGB", image.size, background_rgb)
    base.paste(image.convert("RGBA"), (0, 0), image.convert("RGBA"))
    return base


class PetApp:
    def __init__(self, root):
        storage.ensure_ready()
        self.root = root
        self.themes = self._load_themes()
        self.settings = storage.load_settings()
        try:
            self.interval = max(1, int(self.settings.get("interval", 15)))
        except Exception:
            self.interval = 15
        self.startup = bool(self.settings.get("startup", False))
        self.accent = safe_color(self.settings.get("color"), DEFAULT_ACCENT)
        self.mono_pet = bool(self.settings.get("mono_pet", False))
        self.appearance = self.settings.get("appearance", "system")
        if self.appearance not in APPEARANCE_MODES:
            self.appearance = "system"
        self.occasion_pref = occasions.normalize(self.settings.get("occasion", "auto"))
        self.credit_only = False
        self.visible = True
        self.state = providers.load_state()
        self.usage = {}
        self.theme_key = "octocat"
        self.info = providers.provider(None, self.state)
        self.reload_state()

        now = time.time()
        self.bubble = ""
        self.bubble_until = 0.0
        self._mood = None
        self._mood_until = 0.0
        self._last_interaction = now
        self._idle_expr = "neutral"
        self._idle_expr_until = 0.0
        self._blink_until = 0.0
        self._next_blink = now + random.uniform(1.4, 3.2)
        self._next_idle_event = now + random.uniform(2.2, 4.8)
        self._next_roam = now + random.uniform(9.0, 17.0)
        self._hop_start = 0.0
        self._hop_until = 0.0
        self._roam = None
        self._hover = False
        self._hover_since = 0.0
        self._last_occasion = self.effective_occasion()

        self._cur_yaw = 0.0
        self._cur_pitch = 6.0
        self._cur_roll = 0.0
        self._cur_look = [0.0, 0.0]
        self._manual_yaw = 0.0
        self._manual_pitch = 0.0
        self._manual_until = 0.0

        self._press = None
        self._dragging = False
        self._pending_click = None
        self._photo_cache = {}
        self._current_photo = None
        self._current_photo_key = None
        self._readout_sig = None
        self._hint_color = None
        self._style_preview_photo = None
        self._style_preview_key = None
        self._panel_icon = None
        self.panel = None
        self._panel_tree = None
        self._panel_content = None
        self._panel_refresh_job = None
        self._panel_rendered_node = None
        self._closing = False
        self._tick_id = None
        self._last_reload_bucket = None
        self.menu_pos = (0, 0)

        root.title("Credit Pet")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        try:
            root.attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass
        root.geometry(self._geometry())

        self.canvas = tk.Canvas(
            root, width=WIN_W, height=WIN_H, bg=TRANSPARENT,
            highlightthickness=0, bd=0,
        )
        self.canvas.pack()
        self.pet_item = self.canvas.create_image(WIN_W // 2, PET_Y, anchor="n")
        hint_color = self.ui_palette()["muted"]
        self.hint_item = self.canvas.create_text(
            WIN_W / 2, WIN_H - 8, text="right-click: menu",
            font=("Segoe UI", 7), fill=hint_color, tags="hint",
        )
        self._hint_color = hint_color

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", self.on_menu)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<Enter>", self.on_enter)
        self.canvas.bind("<Leave>", self.on_leave)
        self.canvas.bind("<Motion>", self.on_motion)

        self.radial = radial.RadialMenu(root)
        self.tray = tray.Tray(self)
        self.tray.start()
        if self.startup:
            try:
                if not tray.shortcut_path().exists():
                    tray.set_startup(True)
            except Exception:
                pass
        self.tick()

    def _load_themes(self):
        themes = {}
        folders = [BASE_DIR / "themes"]
        if OUT_DIR.resolve() != BASE_DIR.resolve():
            folders.append(OUT_DIR / "themes")
        for folder in folders:
            if not folder.exists():
                continue
            for path in sorted(folder.glob("*.json")):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(data, dict):
                        continue
                    shape = str(data.get("shape") or path.stem)
                    if shape not in STYLE_DEFAULTS:
                        continue
                    data.setdefault("name", path.stem.replace("_", " ").title())
                    data["shape"] = shape
                    palette = data.get("palette")
                    if not isinstance(palette, dict):
                        data["palette"] = dict(STYLE_DEFAULTS[shape])
                    themes[path.stem] = data
                except Exception:
                    continue
        if not themes:
            for shape in SHAPES:
                themes[shape] = {
                    "name": shape.replace("_", " ").title(),
                    "shape": shape,
                    "palette": dict(STYLE_DEFAULTS[shape]),
                    "description": "",
                }
        return themes

    def theme_order(self):
        ordered = [key for key in SHAPES if key in self.themes]
        ordered += [key for key in self.themes if key not in ordered]
        return ordered

    def effective_occasion(self):
        return occasions.resolve(self.occasion_pref)

    def _geometry(self):
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
        except Exception:
            screen_w, screen_h = 1920, 1080
        try:
            x = int(self.settings.get("x", 1180))
            y = int(self.settings.get("y", 560))
        except Exception:
            x, y = 1180, 560
        x = clamp(x, 0, max(0, screen_w - WIN_W))
        y = clamp(y, 0, max(0, screen_h - WIN_H))
        return f"{WIN_W}x{WIN_H}+{x}+{y}"

    def _assigned_theme(self):
        key = (self.state.get("assignments") or {}).get(self.active, self.info.get("theme"))
        if key in self.themes:
            return key
        order = self.theme_order()
        return order[0] if order else "octocat"

    def reload_state(self):
        self.state = providers.load_state()
        self.active = providers.active_key(self.state)
        self.info = providers.provider(self.active, self.state)
        self.theme_key = self._assigned_theme()
        self.usage = providers.get_usage(self.active, self.state)

    def save_settings(self):
        data = {
            "interval": self.interval,
            "startup": self.startup,
            "color": self.accent,
            "mono_pet": self.mono_pet,
            "appearance": self.appearance,
            "occasion": self.occasion_pref,
        }
        try:
            data["x"] = int(self.root.winfo_x())
            data["y"] = int(self.root.winfo_y())
        except Exception:
            data["x"] = self.settings.get("x", 1180)
            data["y"] = self.settings.get("y", 560)
        try:
            storage.save_settings(data)
        except Exception:
            return
        self.settings = data

    def resolve_dark(self):
        if self.appearance == "dark":
            return True
        if self.appearance == "light":
            return False
        return system_is_dark()

    def ui_palette(self):
        return make_ui(self.resolve_dark())

    def _accent_text(self):
        ui = self.ui_palette()
        return readable_accent(self.accent, ui["dark"])

    def _current_theme(self):
        return self.themes.get(self.theme_key) or next(iter(self.themes.values()))

    def pet_palette(self, plain=False):
        theme = self._current_theme()
        shape = theme.get("shape", "octocat")
        palette = dict(theme.get("palette") or STYLE_DEFAULTS.get(shape, STYLE_DEFAULTS["octocat"]))
        if not plain:
            key = self.effective_occasion()
            palette.update(occasions.palette_overrides(key))
        return palette

    def pet_accessory(self, plain=False):
        if plain:
            return None
        return occasions.accessory_for(self.effective_occasion())

    def _occasion_status_text(self, occ):
        label = occasions.label(occ)
        accessory = occasions.accessory_for(occ)
        if accessory:
            return f"Active now: {label}  ·  accessory: {accessory.replace('_', ' ')}"
        return f"Active now: {label}  ·  no accessory"

    def icon_image(self, size=64):
        theme = self._current_theme()
        shape = theme.get("shape", "octocat")
        palette = self.pet_palette(plain=False)
        accessory = self.pet_accessory(plain=False)
        mono = self.accent if self.mono_pet else None
        return pet3d.render_pet(
            shape, yaw=-10.0, pitch=8.0, size=(size, size),
            palette=None if mono else palette, mono=mono,
            accessory=accessory, expression="neutral", zoom=1.0,
        )

    def make_button(self, parent, text, command):
        ui = self.ui_palette()
        return tk.Button(
            parent, text=text, command=command,
            bg=ui["panel"], fg=ui["text"],
            activebackground=ui["select"], activeforeground=ui["text"],
            relief="ridge", bd=1, padx=8, pady=3,
            highlightthickness=0, cursor="hand2",
        )

    def make_label(self, parent, text, **kwargs):
        ui = self.ui_palette()
        options = {"bg": ui["bg"], "fg": ui["text"]}
        options.update(kwargs)
        return tk.Label(parent, text=text, **options)

    def _entry(self, parent, variable, width=24):
        ui = self.ui_palette()
        return tk.Entry(
            parent, textvariable=variable, width=width, bg=ui["field"],
            fg=ui["text"], insertbackground=ui["text"], relief="flat",
            highlightthickness=1, highlightbackground=ui["border"],
            highlightcolor=ui["border"],
        )

    def _section(self, parent, title, description=None):
        ui = self.ui_palette()
        tk.Label(
            parent, text=title, font=("Segoe UI", 16, "bold"),
            bg=ui["bg"], fg=ui["text"],
        ).pack(anchor="w")
        if description:
            tk.Label(
                parent, text=description, bg=ui["bg"], fg=ui["muted"],
                justify="left", wraplength=580,
            ).pack(anchor="w", pady=(2, 12))

    def _remaining_lines_for(self, usage, enabled=True, key=None):
        if not enabled:
            return ["AI OFF"]
        usage = usage or {}
        if not usage:
            return ["NO DATA"]
        lines = []
        if key == "muse":
            used = usage.get("used")
            extra_used = usage.get("extra_used")
            if used is not None:
                try:
                    lines.append(f"WEEK {format_number(100 - float(used))}% LEFT")
                except Exception:
                    pass
            if extra_used is not None:
                try:
                    lines.append(f"EXTRA {format_number(100 - float(extra_used))}% LEFT")
                except Exception:
                    pass
            elif usage.get("remaining"):
                lines.append(str(usage["remaining"]).upper())
            elif usage.get("left"):
                lines.append(format_left_line(usage["left"]))
            return lines[:2] if lines else ["NO DATA"]
        if usage.get("remaining"):
            lines.append(str(usage["remaining"]).upper())
        elif usage.get("left"):
            lines.append(format_left_line(usage["left"]))
        else:
            used = usage.get("used")
            if used is not None:
                try:
                    lines.append(f"{format_number(100 - float(used))}% LEFT")
                except Exception:
                    pass
        return lines[:2] if lines else ["NO DATA"]

    def remaining_lines(self):
        enabled = providers.is_enabled(self.active, self.state) if self.active else True
        return self._remaining_lines_for(self.usage, enabled, self.active)

    def _wrap_readout(self, text, width=21, max_lines=2):
        lines = []
        current = ""
        for word in str(text).split():
            while len(word) > width:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:width])
                word = word[width:]
            candidate = f"{current} {word}".strip()
            if len(candidate) <= width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
            if len(lines) >= max_lines:
                break
        if current and len(lines) < max_lines:
            lines.append(current)
        return lines[:max_lines] or [""]

    def _readout_lines(self, now):
        if self.credit_only:
            return [line[:19] for line in self.remaining_lines()[:2]]
        if self.bubble and now <= self.bubble_until:
            return self._wrap_readout(self.bubble, width=21, max_lines=2)
        return []

    def say(self, text, seconds=5):
        self.bubble = str(text)
        self.bubble_until = time.time() + float(seconds)

    def set_mood(self, mood, milliseconds=1000):
        if mood not in EXPRESSIONS:
            mood = "happy"
        self._mood = mood
        self._mood_until = time.time() + milliseconds / 1000.0
        self._last_interaction = time.time()
        self._cancel_roam()

    def refresh(self):
        self.reload_state()
        if not self.active:
            self.say("ADD AN AI IN SETTINGS", 5)
        elif not providers.is_enabled(self.active, self.state):
            self.say(f"{self.info['name']} is off - switch it on first", 6)
        else:
            self.set_mood("happy", 1200)
            self.say("CREDITS UPDATED", 4)
        self.tray.refresh()
        self._schedule_panel_refresh()

    def switch_active(self, key):
        state = providers.load_state()
        if key not in {item["key"] for item in providers.providers(state)}:
            return
        if not providers.is_enabled(key, state):
            name = providers.provider(key, state)["name"]
            self.say(f"{name} is off - switch it on first", 6)
            return
        providers.set_active(key)
        self.reload_state()
        self.set_mood("happy", 1000)
        self.tray.refresh()
        self.say(f"{self.info['name']} ACTIVE", 5)
        self._schedule_panel_refresh(select=f"ai:{key}")

    def toggle_enabled(self, key, value=None):
        state = providers.load_state()
        if key not in {item["key"] for item in providers.providers(state)}:
            return
        current = providers.is_enabled(key, state)
        new = current if value is None else bool(value)
        providers.set_enabled(key, new)
        state = providers.load_state()
        name = providers.provider(key, state)["name"]
        if not new and self.active == key:
            fallback = next(
                (
                    item["key"] for item in providers.providers(state)
                    if item["key"] != key and providers.is_enabled(item["key"], state)
                ),
                None,
            )
            if fallback:
                providers.set_active(fallback)
        self.reload_state()
        self.tray.refresh()
        self.say(f"{name} {'ON' if new else 'OFF'}", 4)
        self._schedule_panel_refresh(select=f"ai:{key}")

    def set_theme(self, key, assign_to=None):
        if key not in self.themes:
            return
        target = assign_to or self.active
        if not target:
            self.say("ADD AN AI FIRST", 4)
            return
        providers.assign(target, key)
        self.reload_state()
        self.set_mood("happy", 1200)
        self.tray.refresh()
        name = self.themes[key]["name"]
        target_name = providers.provider(target, self.state)["name"]
        self.say(f"{name} FOR {target_name}", 4)
        self._schedule_panel_refresh(select=f"ai:{target}")

    def set_occasion(self, pref, refresh_panel=True):
        self.occasion_pref = occasions.normalize(pref)
        self.save_settings()
        occ = self.effective_occasion()
        if occ != self._last_occasion:
            self._last_occasion = occ
        self.tray.refresh()
        if not self.credit_only:
            self.set_mood("happy", 900)
        self.say(f"OCCASION {occasions.label(occ).upper()}", 4)
        if refresh_panel:
            self._schedule_panel_refresh(select="occasions")

    def toggle_visible(self):
        self.visible = not self.visible
        if self.visible:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self._touch()
        else:
            self._cancel_roam()
            self._hover = False
            self._hover_since = 0.0
            self.root.withdraw()
        self.tray.refresh()

    def set_startup(self, enabled):
        try:
            tray.set_startup(bool(enabled))
        except Exception as exc:
            messagebox.showerror(
                "Run at startup", f"Could not update the startup shortcut:\n{exc}",
                parent=self.panel if self._panel_alive() else self.root,
            )
            self._schedule_panel_refresh(select="system")
            return
        self.startup = bool(enabled)
        self.save_settings()
        self.tray.refresh()
        self.say(f"Run at startup: {'on' if self.startup else 'off'}", 4)
        self._schedule_panel_refresh(select="system")

    def toggle_startup(self):
        self.set_startup(not self.startup)

    def set_appearance(self, mode):
        if mode not in APPEARANCE_MODES:
            return
        self.appearance = mode
        self.save_settings()
        self.tray.refresh()
        self.say(f"APPEARANCE {mode.upper()}", 4)
        self._schedule_panel_refresh()

    def color_dialog(self):
        chosen = colorchooser.askcolor(
            color=self.accent, title="Accent color",
            parent=self.panel if self._panel_alive() else self.root,
        )
        if not chosen or not chosen[1]:
            return
        self.accent = safe_color(chosen[1], DEFAULT_ACCENT)
        self.save_settings()
        self.tray.refresh()
        self.say(f"ACCENT {self.accent}", 4)
        self._schedule_panel_refresh()

    def reset_colors(self):
        self.accent = DEFAULT_ACCENT
        self.save_settings()
        self.tray.refresh()
        self.say("ACCENT RESET", 4)
        self._schedule_panel_refresh()

    def toggle_mono_pet(self, value=None, refresh_panel=True):
        new = (not self.mono_pet) if value is None else bool(value)
        if new == self.mono_pet:
            return
        self.mono_pet = new
        self.save_settings()
        self.tray.refresh()
        self.say(f"MONO PET {'ON' if new else 'OFF'}", 4)
        if refresh_panel:
            self._schedule_panel_refresh()

    def rename_ai(self, key):
        state = providers.load_state()
        if key not in {item["key"] for item in providers.providers(state)}:
            return
        info = providers.provider(key, state)
        if providers.is_builtin(key):
            messagebox.showinfo(
                "Rename AI", f"{info['name']} is built in and cannot be renamed.",
                parent=self.panel if self._panel_alive() else self.root,
            )
            return
        new_name = simpledialog.askstring(
            "Rename AI", "New name:", initialvalue=info["name"],
            parent=self.panel if self._panel_alive() else self.root,
        )
        if new_name is None:
            return
        try:
            clean = providers.rename_ai(key, new_name)
        except Exception as exc:
            messagebox.showerror("Rename AI", str(exc), parent=self.panel if self._panel_alive() else self.root)
            return
        self.reload_state()
        self.tray.refresh()
        self.say(f"RENAMED TO {clean}", 4)
        self._schedule_panel_refresh(select=f"ai:{key}")

    def remove_ai(self, key):
        state = providers.load_state()
        if key not in {item["key"] for item in providers.providers(state)}:
            return
        name = providers.provider(key, state)["name"]
        if providers.is_builtin(key):
            messagebox.showinfo(
                "Remove AI", f"{name} is built in and cannot be removed.",
                parent=self.panel if self._panel_alive() else self.root,
            )
            return
        if not messagebox.askyesno(
            "Remove AI", f"Remove {name} and its saved credits?",
            parent=self.panel if self._panel_alive() else self.root,
        ):
            return
        providers.remove_ai(key)
        self.reload_state()
        if not self.credit_only:
            self.set_mood("happy", 900)
        self.tray.refresh()
        self.say(f"{name} REMOVED", 4)
        selected = f"ai:{self.active}" if self.active else "ai-list"
        self._schedule_panel_refresh(select=selected)

    def manual_credits(self, key=None):
        key = key or self.active
        if not key:
            messagebox.showinfo(
                "Manual credits", "Add an AI service first, then enter its credits here.",
                parent=self.panel if self._panel_alive() else self.root,
            )
            return
        state = providers.load_state()
        if key not in {item["key"] for item in providers.providers(state)}:
            return
        info = providers.provider(key, state)
        usage = providers.get_usage(key, state) or {}
        ui = self.ui_palette()
        window = tk.Toplevel(self.panel if self._panel_alive() else self.root)
        window.title(f"Manual credits - {info['name']}")
        window.configure(bg=ui["bg"])
        window.resizable(False, False)
        tk.Label(
            window, text=f"Manual credits - {info['name']}",
            font=("Segoe UI", 12, "bold"), bg=ui["bg"], fg=ui["text"],
        ).pack(anchor="w", padx=16, pady=(14, 2))
        tk.Label(
            window, text="Enter percentages used or a remaining balance. Leave unused fields blank.",
            bg=ui["bg"], fg=ui["muted"], justify="left", wraplength=380,
        ).pack(anchor="w", padx=16, pady=(0, 8))

        fields = {}
        definitions = [("Weekly % used" if key == "muse" else "Used %", "used")]
        if key == "muse":
            definitions.append(("Extra % used", "extra_used"))
        definitions += [
            ("Left / balance", "left"),
            ("Resets on", "reset"),
            ("Additional tokens", "topup"),
        ]
        for label, source in definitions:
            row = tk.Frame(window, bg=ui["bg"])
            row.pack(fill="x", padx=16, pady=4)
            tk.Label(
                row, text=label, width=18, anchor="w",
                bg=ui["bg"], fg=ui["text"],
            ).pack(side="left")
            variable = tk.StringVar(value="" if usage.get(source) is None else str(usage.get(source, "")))
            entry = self._entry(row, variable, width=26)
            entry.pack(side="left")
            fields[source] = variable

        def number(variable):
            text = variable.get().strip()
            if not text:
                return None
            try:
                value = float(text)
                return int(value) if value.is_integer() else value
            except ValueError:
                return text

        def save():
            new = {"plan": info["name"], "saved": "manual"}
            numeric = number(fields["used"])
            if numeric is not None:
                new["used"] = numeric
            if "extra_used" in fields:
                extra = number(fields["extra_used"])
                if extra is not None:
                    new["extra_used"] = extra
            for source in ("left", "reset", "topup"):
                text = fields[source].get().strip()
                if text:
                    new[source] = text
            providers.set_usage(key, new)
            self.reload_state()
            if key == self.active:
                self.usage = new
                if not self.credit_only:
                    self.set_mood("happy", 900)
            self.tray.refresh()
            self.say("CREDITS SAVED", 4)
            window.destroy()
            self._schedule_panel_refresh(select=f"ai:{key}")

        buttons = tk.Frame(window, bg=ui["bg"])
        buttons.pack(pady=12)
        self.make_button(buttons, "Save", save).pack(side="left")
        self.make_button(buttons, "Cancel", window.destroy).pack(side="left", padx=6)

    def _cancel_roam(self):
        self._roam = None
        now = time.time()
        self._next_roam = max(
            getattr(self, "_next_roam", now + 10.0), now + random.uniform(8.0, 15.0),
        )

    def _touch(self):
        now = time.time()
        self._last_interaction = now
        self._idle_expr_until = 0.0
        self._next_idle_event = max(self._next_idle_event, now + random.uniform(2.0, 4.5))
        self._cancel_roam()

    def _cancel_pending_click(self):
        pending = self._pending_click
        self._pending_click = None
        if pending:
            try:
                self.root.after_cancel(pending.get("after_id"))
            except Exception:
                pass

    def on_press(self, event):
        if self._closing:
            return
        self._last_interaction = time.time()
        self._cancel_roam()
        press = {
            "x_root": event.x_root, "y_root": event.y_root,
            "last_x_root": event.x_root, "last_y_root": event.y_root,
            "x": self.root.winfo_x(), "y": self.root.winfo_y(),
            "double": False, "mode": None,
        }
        if self._pending_click is not None:
            self._cancel_pending_click()
            press["double"] = True
        self._press = press

    def on_drag(self, event):
        press = self._press
        if not press or self._closing:
            return
        dx = event.x_root - press["x_root"]
        dy = event.y_root - press["y_root"]
        if not self._dragging and abs(dx) < 4 and abs(dy) < 4:
            return
        if press["mode"] is None:
            press["mode"] = "rotate" if (event.state & 0x0001) else "move"
            self._dragging = True
            if not press["double"]:
                self._cancel_pending_click()
            self._mood = "surprised"
            self._mood_until = time.time() + 0.7
            self._last_interaction = time.time()
            self._cancel_roam()
        step_x = event.x_root - press["last_x_root"]
        step_y = event.y_root - press["last_y_root"]
        press["last_x_root"] = event.x_root
        press["last_y_root"] = event.y_root
        if press["mode"] == "rotate":
            self._manual_yaw = ((self._manual_yaw + step_x * 0.75 + 180.0) % 360.0) - 180.0
            self._manual_pitch = clamp(self._manual_pitch - step_y * 0.45, -24.0, 34.0)
            self._manual_until = time.time() + 6.0
            return
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = clamp(press["x"] + dx, 0, max(0, screen_w - WIN_W))
        y = clamp(press["y"] + dy, 0, max(0, screen_h - WIN_H))
        self.root.geometry(f"+{int(x)}+{int(y)}")

    def on_release(self, event):
        press = self._press
        self._press = None
        if not press or self._closing:
            return
        if self._dragging:
            self._dragging = False
            self.save_settings()
            self._mood = "happy"
            self._mood_until = time.time() + 0.8
            return
        if press.get("double"):
            self.open_settings()
            return
        self._mood = "happy"
        self._mood_until = time.time() + 0.5
        self._last_interaction = time.time()

        def fire():
            if self._pending_click is not press:
                return
            self._pending_click = None
            if self._closing or not self.visible:
                return
            self.toggle_credit_view()

        press["after_id"] = self.root.after(CLICK_DELAY_MS, fire)
        self._pending_click = press

    def on_wheel(self, event):
        if self._closing:
            return
        step = 1 if getattr(event, "delta", 0) > 0 else -1
        if event.state & 0x0001:
            self._manual_pitch = clamp(self._manual_pitch + step * 4.0, -24.0, 34.0)
        else:
            self._manual_yaw = ((self._manual_yaw + step * 12.0 + 180.0) % 360.0) - 180.0
        now = time.time()
        self._manual_until = now + 6.0
        self._last_interaction = now
        self._cancel_roam()

    def on_enter(self, event):
        self._hover = True
        self._hover_since = time.time()
        self._last_interaction = time.time()
        self._cancel_roam()

    def on_leave(self, event):
        self._hover = False
        self._hover_since = 0.0

    def on_motion(self, event):
        if self._closing:
            return
        now = time.time()
        self._last_interaction = now
        if self._roam is not None:
            self._roam = None
        self._next_roam = max(self._next_roam, now + 8.0)

    def on_menu(self, event):
        if self._closing:
            return
        self._cancel_pending_click()
        self._last_interaction = time.time()
        self._cancel_roam()
        self.menu_pos = (event.x_root, event.y_root)
        self.radial.show(
            event.x_root, event.y_root, self.radial_pages(),
            palette=self.ui_palette(), accent=self.accent,
        )

    def toggle_credit_view(self, value=None):
        new = (not self.credit_only) if value is None else bool(value)
        if new == self.credit_only:
            return
        self.credit_only = new
        now = time.time()
        self._cancel_roam()
        if new:
            self._mood = None
            self._mood_until = 0.0
            self._manual_yaw = 0.0
            self._manual_pitch = 0.0
            self._manual_until = 0.0
            self._hop_start = 0.0
            self._hop_until = 0.0
            self._cur_yaw = 0.0
            self._cur_pitch = 6.0
            self._cur_roll = 0.0
            self._cur_look = [0.0, 0.0]
            self._last_interaction = now
        else:
            self._last_interaction = now
            self._mood = "happy"
            self._mood_until = now + 0.8
            self._idle_expr_until = 0.0
            self._next_idle_event = now + random.uniform(1.8, 3.8)
            self._next_blink = now + random.uniform(0.8, 2.0)
            self._next_roam = now + random.uniform(8.0, 15.0)
        self.tray.refresh()
        self._schedule_panel_refresh()

    def _start_hop(self, now=None, duration=0.55):
        now = now or time.time()
        self._hop_start = now
        self._hop_until = now + duration

    def _update_roam(self, now):
        if self._roam is not None:
            roam = self._roam
            span = max(0.05, roam["until"] - roam["start"])
            t = clamp((now - roam["start"]) / span, 0.0, 1.0)
            eased = 0.5 - 0.5 * math.cos(math.pi * t)
            x = int(round(roam["x0"] + (roam["x1"] - roam["x0"]) * eased))
            try:
                self.root.geometry(f"+{x}+{roam['y']}")
            except tk.TclError:
                self._roam = None
                return
            if t >= 1.0:
                self._roam = None
                self._next_roam = now + random.uniform(12.0, 24.0)
                self.save_settings()
            return
        if not self.visible or self.credit_only or self._dragging or self._hover:
            return
        if self._panel_alive():
            return
        idle = now - self._last_interaction
        if idle < 7.0 or idle > SLEEP_AFTER - 4.0 or now < self._next_roam:
            return
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
            cur_x = int(self.root.winfo_x())
            cur_y = clamp(int(self.root.winfo_y()), 0, max(0, screen_h - WIN_H))
        except Exception:
            return
        max_x = max(0, screen_w - WIN_W)
        step = random.choice((-1, 1)) * random.randint(32, 68)
        target = clamp(cur_x + step, 0, max_x)
        if target == cur_x:
            target = clamp(cur_x - step, 0, max_x)
        if target == cur_x:
            self._next_roam = now + random.uniform(10.0, 20.0)
            return
        self._roam = {
            "x0": cur_x, "x1": target, "y": cur_y, "start": now,
            "until": now + random.uniform(1.8, 2.8),
        }

    def _update_idle(self, now, sleeping, hopping):
        if now >= self._next_blink:
            if not sleeping:
                self._blink_until = now + 0.13
            self._next_blink = now + (
                random.uniform(3.4, 6.0) if sleeping else random.uniform(2.2, 5.2)
            )
        if self.credit_only or sleeping or self._hover or hopping or now < self._mood_until:
            return
        if now >= self._next_idle_event:
            if now >= self._idle_expr_until:
                self._idle_expr = random.choice(
                    ("happy", "happy", "curious", "curious", "wink", "surprised", "love")
                )
                self._idle_expr_until = now + random.uniform(1.2, 2.4)
                if not self._roam and random.random() < 0.34:
                    self._start_hop(now)
                    self._idle_expr = "happy"
                    self._idle_expr_until = max(self._idle_expr_until, self._hop_until)
            self._next_idle_event = max(self._idle_expr_until, now) + random.uniform(2.8, 6.5)

    def _update_orientation(self, now):
        if self.credit_only:
            self._cur_yaw = 0.0
            self._cur_pitch = 6.0
            self._cur_roll = 0.0
            self._cur_look = [0.0, 0.0]
            return
        try:
            pointer_x, pointer_y = self.root.winfo_pointerxy()
            center_x = self.root.winfo_x() + WIN_W / 2.0
            center_y = self.root.winfo_y() + PET_Y + PET_H * 0.48
        except Exception:
            return
        dx = clamp((pointer_x - center_x) / 190.0, -1.2, 1.2)
        dy = clamp((pointer_y - center_y) / 145.0, -1.2, 1.2)
        look_target = (clamp(dx, -1.0, 1.0), clamp(dy, -1.0, 1.0))
        if self._manual_until and now >= self._manual_until:
            self._manual_until = 0.0
            self._manual_yaw = 0.0
            self._manual_pitch = 0.0
        if self._manual_until:
            yaw_target = self._manual_yaw
            pitch_target = self._manual_pitch
            factor = 0.30
        else:
            yaw_target = clamp(dx * 26.0, -26.0, 26.0)
            pitch_target = clamp(6.0 - dy * 13.0, -9.0, 22.0)
            factor = 0.18
        self._cur_yaw += (yaw_target - self._cur_yaw) * factor
        self._cur_pitch += (pitch_target - self._cur_pitch) * factor
        self._cur_look[0] += (look_target[0] - self._cur_look[0]) * 0.32
        self._cur_look[1] += (look_target[1] - self._cur_look[1]) * 0.32

    def _photo_for(self, now, sleeping, hopping, blink):
        theme = self._current_theme()
        shape = theme.get("shape", "octocat")
        plain = self.credit_only
        occ = self.effective_occasion()
        mono = self.accent if self.mono_pet else ""
        yaw = int(round(self._cur_yaw))
        pitch = int(round(self._cur_pitch))
        roll = int(round(self._cur_roll))
        look_x4 = int(round(self._cur_look[0] * 4.0))
        look_y4 = int(round(self._cur_look[1] * 4.0))
        expression = "neutral"
        if not plain:
            if self._mood and now < self._mood_until:
                expression = self._mood
            elif self._roam is not None or hopping:
                expression = "happy"
            elif self._hover and now - self._hover_since >= 0.12:
                expression = "curious"
            elif sleeping:
                expression = "sleepy"
            elif now < self._idle_expr_until and self._idle_expr in EXPRESSIONS:
                expression = self._idle_expr
        blink_on = bool(blink and not plain and expression not in ("sleepy", "wink"))
        flap = 1 if hopping and not plain else 0
        key = (
            self.theme_key, occ, plain, mono, shape, yaw, pitch, roll,
            look_x4, look_y4, expression, blink_on, flap,
        )
        photo = self._photo_cache.get(key)
        if photo is None:
            pil = pet3d.render_pet(
                shape, yaw=yaw, pitch=pitch, roll=roll,
                look=(look_x4 / 4.0, look_y4 / 4.0), blink=blink_on,
                expression=expression, flap=flap,
                accessory=self.pet_accessory(plain=plain),
                palette=self.pet_palette(plain=plain),
                mono=mono or None, size=(PET_W, PET_H), zoom=1.0,
            )
            photo = ImageTk.PhotoImage(pil, master=self.root)
            if len(self._photo_cache) >= 48:
                for old_key in list(self._photo_cache):
                    if old_key != self._current_photo_key:
                        self._photo_cache.pop(old_key, None)
                        break
            self._photo_cache[key] = photo
        if key != self._current_photo_key:
            self.canvas.itemconfigure(self.pet_item, image=photo)
            self._current_photo_key = key
        self._current_photo = photo

    def tick(self):
        if self._closing:
            return
        now = time.time()
        if self._mood and now >= self._mood_until:
            self._mood = None
            self._mood_until = 0.0
        if self._hover and not self.credit_only:
            self._last_interaction = now
        sleeping = (not self.credit_only) and (now - self._last_interaction > SLEEP_AFTER)
        self._update_roam(now)
        hopping = (not self.credit_only) and (self._hop_start <= now < self._hop_until)
        self._update_idle(now, sleeping, hopping)
        blink = now < self._blink_until

        if self.visible:
            self._update_orientation(now)
            self._photo_for(now, sleeping, hopping, blink)
            bob = 0.0 if self.credit_only else math.sin(now * 1.8) * 1.2
            hop = 0.0
            if hopping:
                span = max(0.08, self._hop_until - self._hop_start)
                t = clamp((now - self._hop_start) / span, 0.0, 1.0)
                hop = -15.0 * math.sin(math.pi * t)
            try:
                self.canvas.coords(self.pet_item, WIN_W / 2.0, PET_Y + bob + hop)
            except tk.TclError:
                pass

            ui = self.ui_palette()
            color = radial.shade(self.accent, -0.35 if not ui["dark"] else 0.2)
            lines = self._readout_lines(now)
            signature = (tuple(lines), color)
            if signature != self._readout_sig:
                self.canvas.delete("readout")
                if lines:
                    pixelfont.draw(
                        self.canvas, "\n".join(lines), WIN_W / 2.0, 3, 2, color,
                        tags="readout",
                    )
                self._readout_sig = signature
            if ui["muted"] != self._hint_color:
                self._hint_color = ui["muted"]
                self.canvas.itemconfigure(self.hint_item, fill=self._hint_color)

        bucket = int(now) // max(1, self.interval * 60)
        if self._last_reload_bucket is None:
            self._last_reload_bucket = bucket
        elif bucket != self._last_reload_bucket:
            self._last_reload_bucket = bucket
            self.reload_state()
            self.tray.refresh()
            self._schedule_panel_refresh()

        if not self._closing:
            try:
                self._tick_id = self.root.after(TICK_MS, self.tick)
            except tk.TclError:
                self._tick_id = None

    def quit(self):
        if self._closing:
            return
        self._closing = True
        try:
            self.save_settings()
        except Exception:
            pass
        self._cancel_pending_click()
        if self._tick_id is not None:
            try:
                self.root.after_cancel(self._tick_id)
            except Exception:
                pass
            self._tick_id = None
        for action in (self.radial.hide, self.tray.stop):
            try:
                action()
            except Exception:
                pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def radial_pages(self):
        def jump(index):
            def action():
                self.radial.show(
                    *self.menu_pos, pages,
                    palette=self.ui_palette(), accent=self.accent,
                )
                self.radial.page = index
                self.radial._draw()
            return action

        def chunks(items, size):
            groups = [items[i:i + size] for i in range(0, len(items), size)]
            return groups or [[]]

        state = providers.load_state()
        ai_items = []
        for item in providers.enabled_providers(state):
            active = item["key"] == self.active
            ai_items.append({
                "label": ("* " if active else "") + item["name"][:14],
                "caption": "current" if active else "",
                "action": lambda k=item["key"]: self.switch_active(k),
            })
        ai_items.append({
            "label": "Manage AI",
            "caption": "add / edit",
            "action": lambda: self.open_settings(select="add-ai"),
        })

        style_items = []
        for key in self.theme_order():
            theme = self.themes[key]
            style_items.append({
                "label": theme.get("name", key)[:14],
                "caption": "current" if key == self.theme_key else "",
                "action": lambda k=key: self.set_theme(k),
            })

        occasion_items = []
        for key in occasions.ORDER:
            occasion_items.append({
                "label": occasions.label(key)[:14],
                "caption": "current" if key == self.occasion_pref else "",
                "action": lambda k=key: self.set_occasion(k),
            })

        look_items = [
            {"label": "Pick color", "caption": self.accent, "action": self.color_dialog},
            {"label": "Light", "action": lambda: self.set_appearance("light")},
            {"label": "Dark", "action": lambda: self.set_appearance("dark")},
            {"label": "System", "action": lambda: self.set_appearance("system")},
            {"label": "Mono pet", "caption": "ON" if self.mono_pet else "OFF", "action": self.toggle_mono_pet},
            {"label": "Reset color", "action": self.reset_colors},
        ]

        ai_chunks = chunks(ai_items, 7)
        style_chunks = chunks(style_items, 7)
        occasion_chunks = chunks(occasion_items, 6)
        ai_index = 1
        style_index = ai_index + len(ai_chunks)
        occasion_index = style_index + len(style_chunks)
        look_index = occasion_index + len(occasion_chunks)
        active_name = self.info.get("name", "No AI") if self.active else "No AI"
        main = [
            {"label": "AI", "caption": active_name[:16], "action": jump(ai_index)},
            {"label": "Styles", "caption": "3D pets", "action": jump(style_index)},
            {
                "label": "Occasion",
                "caption": occasions.label(self.effective_occasion())[:16],
                "action": jump(occasion_index),
            },
            {"label": "Look", "caption": "color / UI", "action": jump(look_index)},
            {
                "label": "Credits view",
                "caption": "ON" if self.credit_only else "OFF",
                "action": self.toggle_credit_view,
            },
            {"label": "Refresh", "action": self.refresh},
            {"label": "Manual", "action": self.manual_credits},
            {"label": "Settings", "action": self.open_settings},
            {
                "label": "Hide" if self.visible else "Show",
                "action": self.toggle_visible,
            },
            {"label": "Quit", "action": self.quit},
        ]
        ai_pages = [
            {"title": f"AI {index + 1}/{len(ai_chunks)}", "items": group}
            for index, group in enumerate(ai_chunks)
        ]
        style_pages = [
            {"title": f"Styles {index + 1}/{len(style_chunks)}", "items": group}
            for index, group in enumerate(style_chunks)
        ]
        occasion_pages = [
            {"title": f"Occasion {index + 1}/{len(occasion_chunks)}", "items": group}
            for index, group in enumerate(occasion_chunks)
        ]
        pages = (
            [{"title": "Credit Pet", "items": main}]
            + ai_pages + style_pages + occasion_pages
            + [{"title": "Colors", "items": look_items}]
        )
        return pages

    def _configure_ttk(self, parent):
        ui = self.ui_palette()
        style = ttk.Style(parent)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "CreditPet.Treeview", background=ui["panel"],
            fieldbackground=ui["panel"], foreground=ui["text"],
            bordercolor=ui["border"], lightcolor=ui["panel"],
            darkcolor=ui["panel"], rowheight=26, font=("Segoe UI", 9),
        )
        style.map(
            "CreditPet.Treeview",
            background=[("selected", ui["select"])],
            fieldbackground=[("!disabled", ui["panel"])],
            foreground=[("selected", ui["text"])],
        )
        style.configure(
            "CreditPet.TCombobox", fieldbackground=ui["field"],
            background=ui["panel"], foreground=ui["text"],
            arrowcolor=ui["text"],
        )
        style.map(
            "CreditPet.TCombobox",
            fieldbackground=[("readonly", ui["field"])],
            foreground=[("readonly", ui["text"])],
            selectbackground=[("readonly", ui["select"])],
            selectforeground=[("readonly", ui["text"])],
        )

    def _panel_alive(self):
        try:
            return bool(self.panel is not None and self.panel.winfo_exists())
        except Exception:
            return False

    def _close_panel(self):
        if self._panel_refresh_job is not None:
            try:
                self.root.after_cancel(self._panel_refresh_job)
            except Exception:
                pass
            self._panel_refresh_job = None
        panel = self.panel
        self.panel = None
        self._panel_tree = None
        self._panel_content = None
        self._style_preview_photo = None
        self._style_preview_key = None
        self._panel_rendered_node = None
        self._panel_icon = None
        if panel is not None:
            try:
                panel.destroy()
            except tk.TclError:
                pass

    def open_settings(self, select=None):
        if self._closing:
            return
        if self._panel_alive():
            if select:
                self._rebuild_panel_tree(select)
            try:
                self.panel.deiconify()
                self.panel.lift()
                self.panel.focus_force()
            except tk.TclError:
                pass
            return
        ui = self.ui_palette()
        panel = tk.Toplevel(self.root)
        self.panel = panel
        self._panel_rendered_node = None
        self._style_preview_key = None
        panel.title("Credit Pet - Settings")
        panel.configure(bg=ui["bg"])
        try:
            screen_w = panel.winfo_screenwidth()
            screen_h = panel.winfo_screenheight()
        except Exception:
            screen_w, screen_h = 1366, 768
        width = min(880, max(700, screen_w - 40))
        height = min(580, max(500, screen_h - 80))
        x = max(10, (screen_w - width) // 2)
        y = max(10, (screen_h - height) // 2)
        panel.geometry(f"{width}x{height}+{x}+{y}")
        panel.attributes("-topmost", True)
        panel.protocol("WM_DELETE_WINDOW", self._close_panel)
        self._configure_ttk(panel)
        tree = ttk.Treeview(
            panel, show="tree", selectmode="browse", style="CreditPet.Treeview",
        )
        tree.column("#0", width=210, stretch=False)
        tree.pack(side="left", fill="y", padx=(10, 0), pady=10)
        self._panel_tree = tree
        content = tk.Frame(panel, bg=ui["bg"])
        content.pack(side="left", fill="both", expand=True, padx=14, pady=10)
        self._panel_content = content
        tree.bind("<<TreeviewSelect>>", self._on_panel_select)
        self._rebuild_panel_tree(select)

    def _rebuild_panel_tree(self, select=None):
        tree = self._panel_tree
        if not self._panel_alive() or tree is None:
            return
        try:
            prior = tree.selection()[0] if tree.selection() else None
        except tk.TclError:
            prior = None
        target = select or prior
        try:
            for item in tree.get_children(""):
                tree.delete(item)
            state = providers.load_state()
            ais = providers.providers(state)
            tree.insert("", "end", iid="ai-list", text="AI Services", open=True)
            for item in ais:
                tree.insert("ai-list", "end", iid=f"ai:{item['key']}", text=item["name"])
            tree.insert("ai-list", "end", iid="add-ai", text="+ Add AI service")
            tree.insert("", "end", iid="styles", text="Pet styles")
            tree.insert("", "end", iid="occasions", text="Occasions")
            tree.insert("", "end", iid="colors", text="Appearance & color")
            tree.insert("", "end", iid="system", text="System")
            valid = target if target and tree.exists(target) else None
            if valid is None:
                active_key = providers.active_key(state)
                if active_key and tree.exists(f"ai:{active_key}"):
                    valid = f"ai:{active_key}"
                elif ais:
                    valid = f"ai:{ais[0]['key']}"
                else:
                    valid = "add-ai"
            self._panel_rendered_node = None
            tree.selection_set(valid)
            tree.focus(valid)
            tree.see(valid)
            self._render_panel()
        except tk.TclError:
            return

    def _on_panel_select(self, event=None):
        tree = self._panel_tree
        if not self._panel_alive() or tree is None:
            return
        try:
            selected = tree.selection()
        except tk.TclError:
            return
        if not selected:
            return
        if selected[0] == self._panel_rendered_node:
            return
        self._render_panel()

    def _select_panel_node(self, node):
        tree = self._panel_tree
        if not self._panel_alive() or tree is None:
            return
        try:
            if not tree.exists(node):
                return
            tree.selection_set(node)
            tree.focus(node)
            tree.see(node)
        except tk.TclError:
            return
        self._render_panel()

    def _schedule_panel_refresh(self, select=None):
        if not self._panel_alive():
            return
        if self._panel_refresh_job is not None:
            try:
                self.root.after_cancel(self._panel_refresh_job)
            except Exception:
                pass
            self._panel_refresh_job = None

        def run():
            self._panel_refresh_job = None
            if self._closing or not self._panel_alive():
                return
            self._rebuild_panel_tree(select)

        try:
            self._panel_refresh_job = self.root.after(20, run)
        except tk.TclError:
            self._panel_refresh_job = None

    def _render_panel(self):
        if not self._panel_alive():
            return
        tree = self._panel_tree
        content = self._panel_content
        if tree is None or content is None:
            return
        try:
            selected = tree.selection()
            node = selected[0] if selected else "ai-list"
            if node.startswith("ai:") and not tree.exists(node):
                node = "ai-list"
        except tk.TclError:
            return
        self._panel_rendered_node = node
        self._style_preview_photo = None
        self._style_preview_key = None
        for child in list(content.winfo_children()):
            child.destroy()
        try:
            if node in ("ai-list", "add-ai"):
                self._render_ai_list_page(content)
            elif node.startswith("ai:"):
                self._render_ai_page(content, node[3:])
            elif node == "styles":
                self._render_styles_page(content)
            elif node == "occasions":
                self._render_occasions_page(content)
            elif node == "colors":
                self._render_colors_page(content)
            else:
                self._render_system_page(content)
        except tk.TclError:
            return

    def _add_ai(self, name_variable):
        clean = name_variable.get().strip()
        try:
            key = providers.add_ai(clean)
        except Exception as exc:
            messagebox.showerror(
                "Add AI", str(exc),
                parent=self.panel if self._panel_alive() else self.root,
            )
            return
        self.reload_state()
        if not self.credit_only:
            self.set_mood("happy", 900)
        self.tray.refresh()
        self.say(f"{providers.provider(key, self.state)['name']} ADDED", 4)
        self._schedule_panel_refresh(select=f"ai:{key}")

    def _save_interval(self, value):
        try:
            self.interval = clamp(int(value), 1, 240)
        except (TypeError, ValueError):
            self._schedule_panel_refresh(select="system")
            return
        self._last_reload_bucket = None
        self.save_settings()
        self.say(f"RELOAD EVERY {self.interval} MIN", 4)
        self._schedule_panel_refresh(select="system")

    def _render_ai_list_page(self, parent):
        ui = self.ui_palette()
        self._section(
            parent, "AI services",
            "Muse is built in, so it is always available and never needs an API key. "
            "Add a custom AI service for each other plan you use, "
            "then enter its credits manually. Nothing is fetched from the internet.",
        )
        state = providers.load_state()
        ais = providers.providers(state)
        active = providers.active_key(state)
        if ais:
            listbox = tk.Listbox(
                parent, height=min(7, max(2, len(ais))), width=44,
                bg=ui["panel"], fg=ui["text"], selectbackground=ui["select"],
                selectforeground=ui["text"], highlightthickness=1,
                highlightbackground=ui["border"], relief="flat",
                activestyle="none", exportselection=False,
            )
            keys = []
            for item in ais:
                key = item["key"]
                keys.append(key)
                flags = []
                if providers.is_builtin(key):
                    flags.append("built-in")
                if key == active:
                    flags.append("active")
                if not providers.is_enabled(key, state):
                    flags.append("off")
                suffix = f"  [{', '.join(flags)}]" if flags else ""
                listbox.insert("end", f"{item['name']}{suffix}")
            listbox.pack(fill="x", pady=(0, 8))
            if active in keys:
                index = keys.index(active)
                listbox.selection_set(index)
                listbox.activate(index)

            def open_selected(event=None):
                selected = listbox.curselection()
                if selected:
                    self._select_panel_node(f"ai:{keys[selected[0]]}")

            listbox.bind("<Double-Button-1>", open_selected)
            row = tk.Frame(parent, bg=ui["bg"])
            row.pack(fill="x", pady=(0, 16))
            self.make_button(row, "Open selected", open_selected).pack(side="left")
        else:
            tk.Label(
                parent, text="No AI services yet. Add your first one below.",
                bg=ui["bg"], fg=ui["muted"],
            ).pack(anchor="w", pady=(0, 16))

        tk.Label(
            parent, text="Add a custom AI service", font=("Segoe UI", 11, "bold"),
            bg=ui["bg"], fg=ui["text"],
        ).pack(anchor="w", pady=(4, 6))
        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=4)
        tk.Label(
            row, text="Name", width=10, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        variable = tk.StringVar()
        entry = self._entry(row, variable, width=30)
        entry.pack(side="left")
        self.make_button(row, "Add AI", lambda: self._add_ai(variable)).pack(side="left", padx=6)
        entry.bind("<Return>", lambda event: self._add_ai(variable))
        tk.Label(
            parent,
            text="New services start with the Octocat style. You can change their style and credits on their page.",
            bg=ui["bg"], fg=ui["muted"], justify="left", wraplength=560,
        ).pack(anchor="w", pady=(8, 0))
        try:
            selected = self._panel_tree.selection()
            if selected and selected[0] == "add-ai":
                entry.focus_set()
        except Exception:
            pass

    def _render_ai_page(self, parent, key):
        ui = self.ui_palette()
        state = providers.load_state()
        items = {item["key"]: item for item in providers.providers(state)}
        if key not in items:
            self._render_ai_list_page(parent)
            return
        info = items[key]
        is_active = providers.active_key(state) == key
        enabled = providers.is_enabled(key, state)
        theme_key = providers.assigned_theme(key, state)
        if theme_key not in self.themes:
            theme_key = "octocat" if "octocat" in self.themes else self.theme_order()[0]
        theme_name = self.themes[theme_key].get("name", theme_key)
        usage = providers.get_usage(key, state) or {}

        tk.Label(
            parent, text=info["name"], font=("Segoe UI", 16, "bold"),
            bg=ui["bg"], fg=ui["text"],
        ).pack(anchor="w")
        status = "Active AI" if is_active else ("Enabled" if enabled else "Disabled")
        tk.Label(
            parent, text=f"{status}  -  style: {theme_name}",
            bg=ui["bg"], fg=self._accent_text() if is_active else ui["muted"],
        ).pack(anchor="w", pady=(2, 12))

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=4)
        tk.Label(
            row, text="Enabled", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        ToggleSwitch(
            row, enabled,
            command=lambda value, k=key: self.toggle_enabled(k, value),
            accent=self.accent, off=ui["off"], muted=ui["muted"],
        ).pack(side="left")

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=4)
        tk.Label(
            row, text="Active AI", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        if is_active:
            tk.Label(
                row, text="Shown on the pet", bg=ui["bg"], fg=self._accent_text(),
            ).pack(side="left")
        else:
            button = self.make_button(row, "Make active", lambda k=key: self.switch_active(k))
            button.pack(side="left")
            if not enabled:
                button.configure(state="disabled")
                tk.Label(
                    row, text="Turn it on first", bg=ui["bg"], fg=ui["muted"],
                ).pack(side="left", padx=8)

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=4)
        tk.Label(
            row, text="Assign pet style", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        order = self.theme_order()
        combo = ttk.Combobox(
            row, values=[self.themes[k].get("name", k) for k in order],
            state="readonly", style="CreditPet.TCombobox", width=24,
        )
        combo.current(order.index(theme_key) if theme_key in order else 0)
        combo.pack(side="left")

        def assign_style():
            index = combo.current()
            if 0 <= index < len(order):
                self.set_theme(order[index], key)

        self.make_button(row, "Assign", assign_style).pack(side="left", padx=6)

        box = tk.Frame(
            parent, bg=ui["panel"], highlightthickness=1,
            highlightbackground=ui["border"],
        )
        box.pack(fill="x", pady=(14, 8))
        tk.Label(
            box, text="Credit readout", font=("Segoe UI", 10, "bold"),
            bg=ui["panel"], fg=ui["text"],
        ).pack(anchor="w", padx=10, pady=(8, 2))
        tk.Label(
            box, text="  |  ".join(self._remaining_lines_for(usage, enabled, key)),
            font=("Consolas", 11, "bold"), bg=ui["panel"], fg=self._accent_text(),
        ).pack(anchor="w", padx=10)
        if usage:
            parts = []
            field_defs = [("Weekly % used" if key == "muse" else "Used %", "used")]
            if key == "muse":
                field_defs.append(("Extra % used", "extra_used"))
            field_defs += [
                ("Left", "left"), ("Resets", "reset"), ("Additional", "topup"),
            ]
            for label, source in field_defs:
                value = usage.get(source)
                if value is not None and value != "":
                    parts.append(f"{label}: {value}")
            detail = "   ".join(parts) if parts else "No credit values saved."
            tk.Label(
                box, text=detail, bg=ui["panel"], fg=ui["muted"],
                justify="left", wraplength=550,
            ).pack(anchor="w", padx=10, pady=(4, 8))
        else:
            tk.Label(
                box,
                text="No credits saved yet. Use Manual credits to enter a balance or used percentage.",
                bg=ui["panel"], fg=ui["muted"], justify="left", wraplength=550,
            ).pack(anchor="w", padx=10, pady=(4, 8))

        actions = tk.Frame(parent, bg=ui["bg"])
        actions.pack(fill="x", pady=(10, 4))
        self.make_button(
            actions, "Manual credits...", lambda k=key: self.manual_credits(k),
        ).pack(side="left")
        if providers.is_builtin(key):
            tk.Label(
                actions, text="Built-in AI (no API key)",
                bg=ui["bg"], fg=ui["muted"],
            ).pack(side="left", padx=8)
        else:
            self.make_button(
                actions, "Rename...", lambda k=key: self.rename_ai(k),
            ).pack(side="left", padx=6)
            self.make_button(
                actions, "Remove...", lambda k=key: self.remove_ai(k),
            ).pack(side="left")
        tk.Label(
            parent,
            text="Credits stay on this computer. There are no API keys or network requests.",
            bg=ui["bg"], fg=ui["muted"],
        ).pack(anchor="w", pady=(8, 0))

    def _render_styles_page(self, parent):
        ui = self.ui_palette()
        self._section(
            parent, "Pet styles",
            "Ten original 3D pets. Pick one to preview it, then assign it to an AI service. "
            "On the desktop, Shift+drag rotates the live pet.",
        )
        order = self.theme_order()
        body = tk.Frame(parent, bg=ui["bg"])
        body.pack(fill="both", expand=True)

        listbox = tk.Listbox(
            body, height=12, width=25, bg=ui["panel"], fg=ui["text"],
            selectbackground=ui["select"], selectforeground=ui["text"],
            highlightthickness=1, highlightbackground=ui["border"],
            relief="flat", activestyle="none", exportselection=False,
        )
        for key in order:
            listbox.insert("end", self.themes[key].get("name", key))
        listbox.pack(side="left", fill="y")

        right = tk.Frame(body, bg=ui["bg"])
        right.pack(side="left", fill="both", expand=True, padx=(16, 0))
        preview_box = tk.Frame(
            right, bg=ui["panel"], width=244, height=210,
            highlightthickness=1, highlightbackground=ui["border"],
        )
        preview_box.pack(anchor="n")
        preview_box.pack_propagate(False)
        preview_label = tk.Label(preview_box, bg=ui["panel"], bd=0)
        preview_label.pack(fill="both", expand=True)
        desc_label = tk.Label(
            right, text="", bg=ui["bg"], fg=ui["muted"],
            justify="left", wraplength=310, height=4, anchor="nw",
        )
        desc_label.pack(anchor="w", fill="x", pady=(8, 0))
        assigned_label = tk.Label(
            right, text="", bg=ui["bg"], fg=self._accent_text(), justify="left",
            wraplength=310,
        )
        assigned_label.pack(anchor="w", fill="x", pady=(2, 0))

        state = providers.load_state()
        active = providers.active_key(state)
        active_theme = self.theme_key if self.theme_key in order else order[0]

        def preview(selected_key):
            theme = self.themes[selected_key]
            shape = theme.get("shape", selected_key)
            palette = dict(
                theme.get("palette")
                or STYLE_DEFAULTS.get(shape, STYLE_DEFAULTS["octocat"])
            )
            palette.update(occasions.palette_overrides(self.effective_occasion()))
            pil = pet3d.render_pet(
                shape, yaw=-16.0, pitch=8.0, expression="happy",
                accessory=self.pet_accessory(plain=False), palette=palette,
                mono=self.accent if self.mono_pet else None,
                size=(240, 202), zoom=1.0,
            )
            flat = paint_rgba_on(radial._rgb(ui["panel"]), pil)
            self._style_preview_photo = ImageTk.PhotoImage(flat, master=self.root)
            preview_label.configure(image=self._style_preview_photo)
            desc_label.configure(
                text=theme.get("description") or f"{theme.get('name', selected_key)} pet style."
            )
            if active:
                assigned = providers.assigned_theme(active, state)
                target_name = providers.provider(active, state)["name"]
                if assigned == selected_key:
                    assigned_label.configure(text=f"Active AI ({target_name}) uses this style.")
                else:
                    assigned_label.configure(text=f"Active AI ({target_name}) uses a different style.")
            else:
                assigned_label.configure(text="Add an AI service to use this style.")

        def on_select(event=None):
            selected = listbox.curselection()
            if not selected:
                return
            key = order[selected[0]]
            self._style_preview_key = key
            preview(key)

        initial = active_theme
        if initial in order:
            listbox.selection_set(order.index(initial))
            listbox.activate(order.index(initial))
            listbox.see(order.index(initial))
        listbox.bind("<<ListboxSelect>>", on_select)
        preview(initial)

        controls = tk.Frame(parent, bg=ui["bg"])
        controls.pack(fill="x", pady=(10, 0))
        tk.Label(
            controls, text="Assign to", width=10, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        ais = providers.providers(state)
        target_keys = [item["key"] for item in ais]
        target_names = [
            f"{item['name']} (active)" if item["key"] == active else item["name"]
            for item in ais
        ]
        target_combo = ttk.Combobox(
            controls, values=target_names or ["No AI services yet"],
            state="readonly" if ais else "disabled",
            style="CreditPet.TCombobox", width=24,
        )
        if target_keys:
            target_combo.current(target_keys.index(active) if active in target_keys else 0)
        target_combo.pack(side="left")

        def assign_selected():
            selected = listbox.curselection()
            target_index = target_combo.current()
            if not selected or target_index < 0 or target_index >= len(target_keys):
                return
            self.set_theme(order[selected[0]], target_keys[target_index])

        assign_button = self.make_button(controls, "Assign style", assign_selected)
        assign_button.pack(side="left", padx=6)
        if not ais:
            assign_button.configure(state="disabled")
            tk.Label(
                controls, text="Add an AI service first", bg=ui["bg"], fg=ui["muted"],
            ).pack(side="left", padx=4)

    def _render_occasions_page(self, parent):
        ui = self.ui_palette()
        self._section(
            parent, "Occasions",
            "Auto follows holidays, night hours, weekends, and the season. "
            "A manual choice overrides auto until you switch back.",
        )
        pref = occasions.normalize(self.occasion_pref)
        occ = self.effective_occasion()
        box = tk.Frame(
            parent, bg=ui["panel"], highlightthickness=1,
            highlightbackground=ui["border"],
        )
        box.pack(fill="x", pady=(0, 14))
        tk.Label(
            box, text=self._occasion_status_text(occ), bg=ui["panel"],
            fg=self._accent_text(), justify="left", wraplength=550,
        ).pack(anchor="w", padx=10, pady=8)

        variable = tk.StringVar(value=pref)
        grid = tk.Frame(parent, bg=ui["bg"])
        grid.pack(fill="x")
        for index, key in enumerate(occasions.ORDER):
            tk.Radiobutton(
                grid, text=occasions.label(key), value=key, variable=variable,
                command=lambda k=key: self.set_occasion(k),
                bg=ui["bg"], fg=ui["text"], selectcolor=ui["panel"],
                activebackground=ui["bg"], activeforeground=ui["text"],
                highlightthickness=0, anchor="w", width=17,
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 20), pady=3)
        tk.Label(
            parent,
            text="Occasions tint the pet palette and add a seasonal accessory. "
                 "The plain credits view always stays neutral.",
            bg=ui["bg"], fg=ui["muted"], justify="left", wraplength=560,
        ).pack(anchor="w", pady=(12, 0))

    def _render_colors_page(self, parent):
        ui = self.ui_palette()
        self._section(
            parent, "Appearance & color",
            "The accent color drives the credit readout, radial menu, controls, and the mono pet. "
            "Light / Dark / System only changes this settings window and menus.",
        )

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text="Accent color", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        tk.Label(
            row, text="    ", bg=self.accent, relief="ridge", width=4,
        ).pack(side="left")
        tk.Label(
            row, text=self.accent, bg=ui["bg"], fg=ui["text"],
        ).pack(side="left", padx=8)
        self.make_button(row, "Pick color...", self.color_dialog).pack(side="left", padx=(4, 4))
        self.make_button(row, "Reset", self.reset_colors).pack(side="left")

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=14)
        tk.Label(
            row, text="Window theme", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        variable = tk.StringVar(value=self.appearance)
        for mode in APPEARANCE_MODES:
            tk.Radiobutton(
                row, text=mode.title(), value=mode, variable=variable,
                command=lambda m=mode: self.set_appearance(m),
                bg=ui["bg"], fg=ui["text"], selectcolor=ui["panel"],
                activebackground=ui["bg"], activeforeground=ui["text"],
                highlightthickness=0,
            ).pack(side="left", padx=(0, 14))

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text="Mono pet", width=17, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        ToggleSwitch(
            row, self.mono_pet,
            command=lambda value: self.toggle_mono_pet(value),
            accent=self.accent, off=ui["off"], muted=ui["muted"],
        ).pack(side="left")
        tk.Label(
            row, text="Tint the pet with the accent color", bg=ui["bg"], fg=ui["muted"],
        ).pack(side="left", padx=8)

    def _render_system_page(self, parent):
        ui = self.ui_palette()
        self._section(
            parent, "System",
            "All AI services, credits, and settings are stored locally on this computer. "
            "Credit Pet does not contact any external service.",
        )

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text="Run at startup", width=20, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        ToggleSwitch(
            row, self.startup, command=lambda value: self.set_startup(value),
            accent=self.accent, off=ui["off"], muted=ui["muted"],
        ).pack(side="left")

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text="Reload local credits", width=20, anchor="w",
            bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        spin = tk.Spinbox(
            row, from_=1, to=240, width=6, bg=ui["field"], fg=ui["text"],
            buttonbackground=ui["panel"], insertbackground=ui["text"],
            relief="flat", highlightthickness=1, highlightbackground=ui["border"],
            highlightcolor=ui["border"],
        )
        spin.delete(0, "end")
        spin.insert(0, str(self.interval))
        spin.pack(side="left")
        tk.Label(row, text="minutes", bg=ui["bg"], fg=ui["muted"]).pack(side="left", padx=6)
        self.make_button(row, "Save", lambda: self._save_interval(spin.get())).pack(side="left")

        row = tk.Frame(parent, bg=ui["bg"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text="Credits view", width=20, anchor="w", bg=ui["bg"], fg=ui["text"],
        ).pack(side="left")
        ToggleSwitch(
            row, self.credit_only, command=lambda value: self.toggle_credit_view(value),
            accent=self.accent, off=ui["off"], muted=ui["muted"],
        ).pack(side="left")
        tk.Label(
            row, text="Plain readout, neutral pet, no accessory",
            bg=ui["bg"], fg=ui["muted"],
        ).pack(side="left", padx=8)

        actions = tk.Frame(parent, bg=ui["bg"])
        actions.pack(fill="x", pady=(18, 4))
        self.make_button(actions, "Refresh credits", self.refresh).pack(side="left")
        self.make_button(actions, "Close settings", self._close_panel).pack(side="left", padx=6)
        self.make_button(actions, "Quit Credit Pet", self.quit).pack(side="left")
        tk.Label(
            parent,
            text="Click the pet for credits, double-click it for settings, or right-click for the radial menu.",
            bg=ui["bg"], fg=ui["muted"], justify="left", wraplength=560,
        ).pack(anchor="w", pady=(12, 0))



def main():
    enable_dpi_awareness()
    root = tk.Tk()
    app = PetApp(root)
    root.protocol("WM_DELETE_WINDOW", app.quit)
    root.mainloop()


if __name__ == "__main__":
    main()
