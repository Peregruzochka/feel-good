# Feel Good

A desktop controller for EMDR therapy: you tune the session parameters, every
committed change saves to the device on its own, and the device drives
vibration, sound and a light strip with a sweeping beam.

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
pytest                        # server, params, marks, connection, data-path resolution
node tests/test_catchup.mjs   # the beam catch-up law, pure module
node tests/test_beat.mjs      # the connection indicator beat, pure module
```

## Dev CLI: connect / disconnect the mock device

The mock device can be taken away and given back while the app is running —
that is what drives the red/green connection indicator and the save errors.

```bash
python tools/device.py disconnect   # «Не подключено»: saves fail, marks stop
python tools/device.py connect      # back online
python tools/device.py status
```

The CLI finds the backend through `tmp/backend.port`, which the app writes on
every start from a source checkout (a frozen exe does not). To pin the port
explicitly, pass it to both sides: `python app/main.py --port 8765` and
`python tools/device.py disconnect --port 8765`.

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
    beat.js          the connection indicator beat (pure module)
  assets/            the single PNG that brands window, tray and taskbar
tools/
  device.py          dev CLI: connect / disconnect / status of the mock device
docs/agents/         agent workflow docs (issue tracker, triage, domain docs)
.scratch/            local specs and tickets per feature
.github/workflows/   CI: tests on PRs, release build on push to the release branch
```

## Releases

Merges to `master` only run the tests — cutting a release is a separate
decision. To release, merge `master` into the `release` branch: that merge
re-runs the tests, builds the app for Windows x64 and Linux x64 (the Linux
build is produced in a Debian 10 container, so the binary needs
glibc ≥ 2.28 — Astra Linux 1.7 and anything newer qualify) and publishes a
GitHub release tagged with the next minor version (`v0.2.0`, `v0.3.0`, ...),
with auto-generated notes from the merged pull requests.

## License

[MIT](LICENSE)
