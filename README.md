# Feel Good

A desktop controller for EMDR therapy: you tune the session parameters, press
send, and the device drives vibration, sound and a light strip with a sweeping
beam.

![Feel Good in action](docs/img/demo.gif)

The window is a PySide6 (QtWebEngine) shell around a local web page served by
an embedded FastAPI server. The page talks to the device over REST and a
WebSocket: parameter changes go out as `POST /device/params`, device status
and beat marks come back over the socket, and the beam strip re-tunes itself
to the device's actual tempo — a small catch-up law glides the beam to the
marks instead of teleporting it.

Out of the box the app runs against a built-in mock device, so everything is
playable without hardware. A real device plugs in behind the `Device`
protocol (see `app/backend/device.py`).

## Run from source

Python 3.14 (the version the pinned stack is tested on) and Node 24 (only for
the catch-up law test suite).

```bash
pip install -r requirements.txt
python app/main.py
```

The window opens; closing it hides the app to the tray, where the session
keeps running — quit from the tray menu.

## Build a standalone exe

```bash
pyinstaller feel-good.spec --noconfirm
```

produces `dist/FeelGood.exe` — a windowed onefile build, no UPX.

## Tests

```bash
pytest                    # server, params, marks, data-path resolution
node tests/test_catchup.mjs  # the beam catch-up law, pure module
```

## Project layout

```
app/
  main.py            Qt window: frameless shell, QWebChannel bridge, tray
  tray.py            tray icon and menu
  bridge.py          window <-> page bridge (titlebar controls)
  resources.py       data files in dev runs and frozen (PyInstaller) runs
  backend/
    server.py        FastAPI app: REST params, WS status/marks broadcaster
    runner.py        uvicorn on a random local port
    device.py        the Device protocol + MockDevice
  static/
    index.html       the whole controller UI
    catchup.js       the beam catch-up law (pure module)
  assets/            the single PNG that brands window, tray and taskbar
prototypes/          HTML design prototypes the app grew from
docs/agents/         agent workflow docs (issue tracker, triage, domain docs)
.scratch/            local specs and tickets per feature
.github/workflows/   CI: tests on PR, release build on merge to master
```

## Releases

Merges to `master` only run the tests — cutting a release is a separate
decision. To release, merge `master` into the `release` branch: that merge
re-runs the tests, builds the app for Windows x64 and Linux x64 (the Linux
build is produced in a Debian 10 container, so the binary needs
glibc ≥ 2.28 — Astra Linux 1.7 and anything newer qualify) and publishes a
GitHub release tagged `v0.1.N`, with auto-generated notes from the merged
pull requests.

## License

[MIT](LICENSE)
