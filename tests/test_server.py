import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app.backend.device import MockDevice
from app.backend.runner import start_server
from app.backend.server import create_app

FULL_PARAMS = {
    "period": 2.4,
    "tail": 72,
    "vibration": [20, 80],
    "volume": [20, 80],
    "audio": "sea",
    "beam": "2F80ED",
}


def receive_status(ws):
    """Statuses and marks share the socket; walk over the marks to the next status."""
    while True:
        message = ws.receive_json()
        if message["type"] == "status":
            return message


def receive_marks(ws, count):
    """Collect the next `count` marks, stepping over any statuses in between."""
    marks = []
    while len(marks) < count:
        message = ws.receive_json()
        if message["type"] == "mark":
            marks.append(message)
    return marks


def intervals_ms(marks):
    return [later["ts"] - earlier["ts"] for earlier, later in zip(marks, marks[1:])]


def test_root_serves_frontend_page():
    client = TestClient(create_app())
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Feel Good" in response.text


def test_server_serves_page_on_a_random_free_port():
    server = start_server()
    try:
        response = httpx.get(server.base_url)
    finally:
        server.stop()

    assert response.status_code == 200
    assert "Feel Good" in response.text


def test_qwebchannel_library_is_served_same_origin():
    client = TestClient(create_app())
    response = client.get("/qwebchannel.js")

    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "QWebChannel" in response.text


def test_device_state_returns_the_mock_device_defaults():
    client = TestClient(create_app())
    response = client.get("/device/state")

    assert response.status_code == 200
    # The prototype's starting values are the agreed defaults, restated here as an
    # independent source of truth rather than imported from the code.
    assert response.json() == FULL_PARAMS


def test_create_app_runs_the_injected_device():
    device = MockDevice(params={"period": 3.2, "tail": 144, "vibration": [10, 90], "volume": [10, 90], "audio": "sea", "beam": "101010"})
    client = TestClient(create_app(device))

    assert client.get("/device/state").json()["period"] == 3.2
    client.post("/device/params", json=dict(FULL_PARAMS, period=5.0))
    assert device.state()["period"] == 5.0


def test_ws_greets_a_new_client_with_the_ready_status():
    client = TestClient(create_app())

    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "status", "state": "ready", "message": "Устройство готово"}


def test_post_params_pushes_sending_then_ready_over_ws():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        response = client.post("/device/params", json=FULL_PARAMS)

        assert response.status_code == 200
        assert receive_status(ws) == {"type": "status", "state": "sending", "message": "Отправляю настройки на устройство…"}
        assert receive_status(ws) == {"type": "status", "state": "ready", "message": "Настройки отправлены на устройство"}


def test_failing_device_pushes_error_over_ws():
    device = MockDevice(params=dict(FULL_PARAMS), apply_delay_s=0)
    device.set_failed(True)
    client = TestClient(create_app(device))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        response = client.post("/device/params", json=FULL_PARAMS)

        assert response.status_code == 503
        assert receive_status(ws)["state"] == "sending"
        assert receive_status(ws)["state"] == "error"


def test_reconnecting_client_gets_the_last_actual_status():
    device = MockDevice(params=dict(FULL_PARAMS), apply_delay_s=0)
    device.set_failed(True)
    client = TestClient(create_app(device))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        client.post("/device/params", json=FULL_PARAMS)
        receive_status(ws)  # sending
        receive_status(ws)  # error
    # The device is still unreachable; a fresh client must not be told "ready".
    with client.websocket_connect("/ws") as ws:
        assert receive_status(ws)["state"] == "error"


def test_post_params_is_accepted_and_the_device_holds_the_new_state():
    client = TestClient(create_app())
    posted = dict(FULL_PARAMS, period=1.5, beam="FF7A00")

    response = client.post("/device/params", json=posted)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert client.get("/device/state").json() == posted


def test_marks_arrive_at_every_extreme_every_half_period():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        client.post("/device/params", json=dict(FULL_PARAMS, period=0.2))
        receive_status(ws)  # sending
        receive_status(ws)  # ready
        marks = receive_marks(ws, 5)

    # `ts` is the server's epoch milliseconds.
    now_ms = time.time() * 1000
    assert all(isinstance(m["ts"], int) and abs(m["ts"] - now_ms) < 5000 for m in marks)
    # The head only stands still at an extreme, so the edges alternate.
    assert all(later["edge"] != earlier["edge"] for earlier, later in zip(marks, marks[1:]))
    # A full sweep takes one period, so neighbouring extremes are half a period apart.
    # The very first interval spans the tempo switch, so it is dropped: a switch
    # interval legitimately lands anywhere between the old and the new half period.
    for interval in intervals_ms(marks)[1:]:
        assert interval == pytest.approx(100, abs=10)


def test_changing_the_period_changes_the_mark_rate():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        client.post("/device/params", json=dict(FULL_PARAMS, period=0.2))
        for _ in range(2):
            receive_status(ws)
        fast = receive_marks(ws, 5)

        client.post("/device/params", json=dict(FULL_PARAMS, period=0.6))
        for _ in range(2):
            receive_status(ws)
        slow = receive_marks(ws, 5)

    # The interval across the switch is the bridge between the tempos, not evidence
    # of either rate; the steady intervals after it are.
    for interval in intervals_ms(fast)[1:]:
        assert interval == pytest.approx(100, abs=15)
    for interval in intervals_ms(slow)[1:]:
        assert interval == pytest.approx(300, abs=15)
