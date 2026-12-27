# Credit Pet

A customizable desktop pet for Windows with multiple visual styles, expressions, occasions, and credit tracking.

## Features

- 10 built-in pet styles with animated idle expressions
- Click, drag, rotate, and scroll interactions
- Radial right-click menu
- Credit view for the built-in Muse service and custom AI services
- Manual credit entry with weekly/extra usage support
- Themes, occasions, accent colors, mono pet mode, and appearance modes
- Optional roaming behavior and periodic credit reload
- Windows system tray menu with quick actions
- Optional run-at-startup shortcut

## Pet Styles

`octocat`, `ducky`, `codey`, `dewey`, `fireball`, `rocky`, `seedy`, `stacky`, `bsod`, `null_signal`

## Run From Source

```powershell
pip install pillow pystray
python pet.py
```

## Build

```powershell
pip install pyinstaller
pyinstaller --noconfirm --clean CreditPet.spec
```

The build output is `dist/CreditPet.exe`. A prebuilt `CreditPet.exe` is included in this repository.

## Controls

- Single click: toggle credit view
- Double click: open settings
- Drag: move the pet
- Shift + drag: rotate
- Mouse wheel / Shift + mouse wheel: adjust orientation
- Right click: open radial menu

## Data

Settings and AI usage data are stored in `%LOCALAPPDATA%\CreditPet\`. Legacy MusePet data is migrated automatically when present.
