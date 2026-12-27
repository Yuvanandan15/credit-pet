import io
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pystray
from pystray import Menu, MenuItem

import occasions
import providers

SHORTCUT_NAME = "Credit Pet.lnk"
LEGACY_SHORTCUT_NAME = "Muse Pet.lnk"


def _startup_dir():
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def shortcut_path():
    return _startup_dir() / SHORTCUT_NAME


def _ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def set_startup(enabled):
    link = shortcut_path()
    link.parent.mkdir(parents=True, exist_ok=True)
    if not enabled:
        link.unlink(missing_ok=True)
        return
    legacy = _startup_dir() / LEGACY_SHORTCUT_NAME
    try:
        legacy.unlink(missing_ok=True)
    except OSError:
        pass

    if getattr(sys, "frozen", False):
        target = sys.executable
        arguments = ""
        working = str(Path(sys.executable).parent)
        icon = sys.executable
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        interpreter = pythonw if pythonw.exists() else Path(sys.executable)
        target = str(interpreter)
        script = Path(__file__).resolve().parent / "pet.py"
        arguments = f'"{script}"'
        working = str(script.parent)
        icon = str(interpreter)

    script = "\n".join([
        "$ErrorActionPreference = 'Stop'",
        "$ws = New-Object -ComObject WScript.Shell",
        f"$s = $ws.CreateShortcut({_ps_quote(link)})",
        f"$s.TargetPath = {_ps_quote(target)}",
        f"$s.Arguments = {_ps_quote(arguments)}",
        f"$s.WorkingDirectory = {_ps_quote(working)}",
        "$s.Description = 'Credit Pet'",
        f"$s.IconLocation = {_ps_quote(icon)}",
        "$s.Save()",
    ])
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0 or not link.exists():
        link.unlink(missing_ok=True)
        detail = (result.stderr or result.stdout or "Could not create startup shortcut").strip()
        raise OSError(detail.splitlines()[0] if detail else "Could not create startup shortcut")


def _notify_entry_names():
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return []
    try:
        import winreg
    except ImportError:
        return []
    target = os.path.normcase(os.path.abspath(sys.executable))
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\NotifyIconSettings")
    except OSError:
        return []
    names = []
    try:
        index = 0
        while True:
            try:
                name = winreg.EnumKey(root, index)
            except OSError:
                break
            index += 1
            try:
                with winreg.OpenKey(root, name) as key:
                    value, _ = winreg.QueryValueEx(key, "ExecutablePath")
            except OSError:
                continue
            if not isinstance(value, str):
                continue
            if os.path.normcase(os.path.abspath(os.path.expandvars(value))) == target:
                names.append(name)
    finally:
        winreg.CloseKey(root)
    return names


def _sync_notify_icon(snapshot=None):
    names = _notify_entry_names()
    if not names:
        return False
    import winreg
    path = r"Control Panel\NotifyIconSettings"
    for name in names:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, f"{path}\\{name}", 0,
                winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE,
            ) as key:
                try:
                    winreg.QueryValueEx(key, "IsPromoted")
                except FileNotFoundError:
                    winreg.SetValueEx(key, "IsPromoted", 0, winreg.REG_DWORD, 1)
                if snapshot:
                    winreg.SetValueEx(key, "IconSnapshot", 0, winreg.REG_BINARY, snapshot)
        except OSError:
            continue
    return True


class Tray:
    def __init__(self, app):
        self.app = app
        self.icon = pystray.Icon(
            "CreditPet", self._image(), "Credit Pet", menu=self._menu(),
        )

    def _image(self):
        return self.app.icon_image(64)

    def _menu(self):
        app = self.app

        def call(function, *args):
            try:
                app.root.after(0, lambda: function(*args))
            except Exception:
                pass

        def ai_action(key):
            def action(icon, item):
                call(app.switch_active, key)
            return action

        def theme_action(key):
            def action(icon, item):
                call(app.set_theme, key)
            return action

        def occasion_action(key):
            def action(icon, item):
                call(app.set_occasion, key)
            return action

        def toggle_action(key):
            def action(icon, item):
                call(app.toggle_enabled, key)
            return action

        def appearance_action(mode):
            def action(icon, item):
                call(app.set_appearance, mode)
            return action

        state = providers.load_state()
        all_ais = providers.providers(state)
        enabled_ais = providers.enabled_providers(state)

        if enabled_ais:
            ai_items = [
                MenuItem(
                    item["name"], ai_action(item["key"]),
                    checked=lambda entry, k=item["key"]: app.active == k,
                    radio=True,
                )
                for item in enabled_ais
            ]
        else:
            ai_items = [MenuItem("No enabled AI services", None, enabled=False)]

        if all_ais:
            on_off_items = [
                MenuItem(
                    item["name"], toggle_action(item["key"]),
                    checked=lambda entry, k=item["key"]: providers.is_enabled(k, state),
                )
                for item in all_ais
            ]
        else:
            on_off_items = [MenuItem("No AI services added yet", None, enabled=False)]

        styles = []
        for key in app.theme_order():
            theme = app.themes[key]
            styles.append(MenuItem(
                theme.get("name", key), theme_action(key),
                checked=lambda entry, k=key: app.theme_key == k,
                radio=True,
            ))

        occasion_items = []
        for key in occasions.ORDER:
            occasion_items.append(MenuItem(
                occasions.label(key), occasion_action(key),
                checked=lambda entry, k=key: app.occasion_pref == k,
                radio=True,
            ))

        look_items = [
            MenuItem(
                "Light", appearance_action("light"),
                checked=lambda entry: app.appearance == "light", radio=True,
            ),
            MenuItem(
                "Dark", appearance_action("dark"),
                checked=lambda entry: app.appearance == "dark", radio=True,
            ),
            MenuItem(
                "System", appearance_action("system"),
                checked=lambda entry: app.appearance == "system", radio=True,
            ),
            Menu.SEPARATOR,
            MenuItem("Pick accent color...", lambda icon, item: call(app.color_dialog)),
            MenuItem(
                "Mono pet", lambda icon, item: call(app.toggle_mono_pet),
                checked=lambda entry: app.mono_pet,
            ),
            MenuItem("Reset accent", lambda icon, item: call(app.reset_colors)),
        ]

        active_name = app.info.get("name", "No AI")
        return Menu(
            MenuItem(
                "Show pet", lambda icon, item: call(app.toggle_visible),
                checked=lambda entry: app.visible, default=True,
            ),
            MenuItem(
                "Credits view", lambda icon, item: call(app.toggle_credit_view),
                checked=lambda entry: app.credit_only,
            ),
            MenuItem("Refresh credits", lambda icon, item: call(app.refresh)),
            MenuItem("Manual credits...", lambda icon, item: call(app.manual_credits)),
            Menu.SEPARATOR,
            MenuItem("Active AI", Menu(*ai_items)),
            MenuItem("On / Off", Menu(*on_off_items)),
            MenuItem("Pet style", Menu(*styles)),
            MenuItem("Occasion", Menu(*occasion_items)),
            MenuItem("Appearance & color", Menu(*look_items)),
            Menu.SEPARATOR,
            MenuItem("Settings...", lambda icon, item: call(app.open_settings)),
            MenuItem(
                "Run at startup", lambda icon, item: call(app.toggle_startup),
                checked=lambda entry: app.startup,
            ),
            Menu.SEPARATOR,
            MenuItem("Quit", lambda icon, item: call(app.quit)),
        )

    def _snapshot_png(self):
        buffer = io.BytesIO()
        self.app.icon_image(40).save(buffer, format="PNG")
        return buffer.getvalue()

    def _sync_shell(self):
        if os.name != "nt" or not getattr(sys, "frozen", False):
            return False
        try:
            return _sync_notify_icon(self._snapshot_png())
        except Exception:
            return False

    def _start_shell_sync(self):
        for _ in range(60):
            if _notify_entry_names():
                self._sync_shell()
                return
            time.sleep(0.5)

    def start(self):
        threading.Thread(target=self.icon.run, daemon=True).start()
        if os.name == "nt" and getattr(sys, "frozen", False):
            threading.Thread(target=self._start_shell_sync, daemon=True).start()

    def refresh(self):
        try:
            self.icon.icon = self._image()
            self.icon.menu = self._menu()
            self.icon.update_menu()
            self._sync_shell()
        except Exception:
            pass

    def stop(self):
        try:
            self.icon.stop()
        except Exception:
            pass

    def notify(self, message):
        try:
            self.icon.notify(message, "Credit Pet")
        except Exception:
            pass
