"""Dev CLI for the mock device: connect, disconnect or ask for the current state.

The desktop app must be running: the CLI talks to its backend over HTTP. The port
comes from --port or from tmp/backend.port, which the app writes on every start
from a source checkout.

    ./.venv/Scripts/python.exe tools/device.py disconnect
    ./.venv/Scripts/python.exe tools/device.py connect --port 8765
    ./.venv/Scripts/python.exe tools/device.py status
"""

import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT_FILE = ROOT / "tmp" / "backend.port"
TIMEOUT_S = 3

# The wording mirrors the on-screen indicator.
WORDS = {True: "Подключено", False: "Не подключено"}
COMMANDS = {"connect": True, "disconnect": False}


def _port(args: argparse.Namespace) -> int:
    if args.port is not None:
        return args.port
    try:
        return int(PORT_FILE.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        sys.exit(f"Не знаю порт бэкенда: {PORT_FILE} не читается. Запусти приложение или передай --port N.")


def _request(port: int, method: str, path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        sys.exit(f"Бэкенд ответил {error.code}: {detail}")
    except (urllib.error.URLError, TimeoutError):
        sys.exit(f"Бэкенд на порту {port} не отвечает — приложение запущено?")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["connect", "disconnect", "status"])
    parser.add_argument("--port", type=int, default=None, help="порт бэкенда (по умолчанию — из tmp/backend.port)")
    args = parser.parse_args()

    port = _port(args)
    if args.command == "status":
        message = _request(port, "GET", "/device/connection")
    else:
        message = _request(port, "POST", "/device/connection", {"connected": COMMANDS[args.command]})
    print(f"{port}: {WORDS[message['connected']]}")


if __name__ == "__main__":
    main()
