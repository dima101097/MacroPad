# MacroPad — configurator (version 1.1)

[Українська](README.uk.md) · **English**

Repository: https://github.com/dima101097/MacroPad · new versions are in [Releases](https://github.com/dima101097/MacroPad/releases)

A configurator for the **"3 keys + knob"** macro pad
(VID 1189 / PID 8890, Legacy protocol). The communication protocol is ported
from [rOzzy1987/MacroPad](https://github.com/rOzzy1987/MacroPad) (GPL-3.0).

![Firmware](docs/screenshots/en/01-proshyvka.png)

## Download

A ready-to-run **`MacroPad.exe`** is in
[Releases](https://github.com/dima101097/MacroPad/releases). No Python
needed; profiles are kept in the `profiles` folder next to the exe.

The interface is available in **Ukrainian and English**: Settings → General →
Language (the app restarts to apply it). On the first run the language follows
the Windows language.

## Running from source

Double-click **`run.bat`** — it installs the dependencies and starts the app.
Or manually:

```
py -3 -m pip install -r requirements.txt
py -3 -m macropad_app
```

Requires Python 3.10+.

## Building the exe

**`build.bat`** builds a self-contained **`dist\MacroPad.exe`** (PyInstaller,
single file). Profiles live in the `profiles` folder next to the exe.

Protocol tests (the bytes written to the pad):

```
py -3 -m unittest discover tests
```

## Interface

One window with a drawn pad and three modes in the top bar. All settings open
in floating windows you can drag by their header. The action window looks the
same in both modes: "Action type" → "Action" → collapsed "Ready actions" →
"Clear" / main button at the bottom; background mode adds "Free code" and
"Double press" sections.

Exactly one mode works at a time: each has a toggle, turning one on turns the
others off, and a green dot in the top bar shows the active mode.

- **Firmware** — the pad works from its own memory, no app needed. Click a
  key or a knob zone (◀ turn left, ⦿ press, ▶ turn right). The editor offers
  keys (macro of up to 5 steps, shortcut capture, ready shortcuts, keys that
  can't be captured), media, or mouse with modifiers. "Write this action" /
  "Write all to the pad", lighting (3 modes), clearing a key or the whole pad.
  "Profiles and sets" — save/load profiles, import from a file, 5 ready sets.
- **Background mode** — the pad is flashed once with free codes F13–F24
  ("Flash free codes"), then the app performs the actions: a shortcut, text,
  or opening an app/file/URL/command (sleep, shutdown, lock…). Profiles
  switch with a double press (knob or a key) or automatically by the active
  app. A separate action on double press, with the same ready actions as for
  a single press.
- **Auto-flash** — the pad is reflashed with a saved profile when an app from
  a rule becomes active; otherwise the default profile is used. Keys work in
  hardware, even in games. Mutually exclusive with background mode.
- **Settings** (gear): language (Ukrainian / English), theme
  (auto/dark/light), start with Windows, minimize to tray, double presses and
  their time (150–1500 ms), debug log; look and position of on-screen
  notifications; behavior when the pad connects; update check and links.

## Screenshots

| | |
|---|---|
| ![Action editor](docs/screenshots/en/02-redaktor-dii.png) | ![Profiles and ready sets](docs/screenshots/en/03-profili-proshyvky.png) |
| Action editor: macro of up to 5 steps | Firmware profiles and ready sets |
| ![Background mode](docs/screenshots/en/04-fonovyi-rezhym.png) | ![Background action](docs/screenshots/en/05-fon-redaktor.png) |
| Background mode: profiles and free codes | Action, free code, double press |
| ![Background profiles](docs/screenshots/en/06-fon-profili.png) | ![Auto-flash](docs/screenshots/en/07-avtoproshyvka.png) |
| Profiles, app link, switching | Auto-flash: "app → profile" rules |
| ![Settings](docs/screenshots/en/08-nalashtuvannia.png) | ![Light theme](docs/screenshots/en/09-svitla-tema.png) |
| Notification settings | Light theme |

The pad's memory **cannot be read** — the app shows what you wrote through it
(the state is kept in `profiles/`).

## Structure

- `macropad_app/pad.py` — HID connection and the Legacy protocol
- `macropad_app/store.py` — firmware profiles and config (JSON)
- `macropad_app/engine.py` — global F13–F24 capture, running actions
- `macropad_app/system.py` — paths, log, autostart, active window, updates
- `macropad_app/keys.py` — key codes and ready actions
- `macropad_app/ui_kit.py` — theme, widgets, floating windows, pad drawing, OSD
- `macropad_app/panels.py` — action editor, profiles, settings
- `macropad_app/app.py` — main window and mode logic
- `macropad_app/i18n.py` — interface language (English translation)
- `tests/test_pad.py` — pinned protocol bytes
- `docs/screenshots/en`, `docs/screenshots/uk` — README screenshots
