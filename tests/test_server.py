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
    "beam": "F08030",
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
        assert receive_status(ws) == {"type": "status", "state": "sending", "message": "Сохраняю параметры…"}
        assert receive_status(ws) == {"type": "status", "state": "ready", "message": "Параметры сохранены"}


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


def marks_after_period_post(ws, client, period, count=5):
    """Collect `count` marks after a period POST, stepping over the sending/ready statuses."""
    client.post("/device/params", json=dict(FULL_PARAMS, period=period))
    receive_status(ws)  # sending
    receive_status(ws)  # ready
    return receive_marks(ws, count)


# An interval across a tempo switch is the bridge between the old and the new half
# period, not evidence of either rate; only the steady intervals after it are.
STEADY_INTERVALS = slice(1, None)


def test_marks_arrive_at_every_extreme_every_half_period():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        marks = marks_after_period_post(ws, client, 0.2)

    # `ts` is the server's epoch milliseconds.
    now_ms = time.time() * 1000
    assert all(isinstance(m["ts"], int) and abs(m["ts"] - now_ms) < 5000 for m in marks)
    # The head only stands still at an extreme, so the edges alternate.
    assert all(later["edge"] != earlier["edge"] for earlier, later in zip(marks, marks[1:]))
    # A full sweep takes one period, so neighbouring extremes are half a period apart.
    for interval in intervals_ms(marks)[STEADY_INTERVALS]:
        assert interval == pytest.approx(100, abs=10)


def test_marks_follow_a_period_posted_before_any_client_connected():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))
    client.post("/device/params", json=dict(FULL_PARAMS, period=0.2))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        marks = receive_marks(ws, 4)

    for interval in intervals_ms(marks):
        assert interval == pytest.approx(100, abs=10)


def test_changing_the_period_changes_the_mark_rate():
    client = TestClient(create_app(device=MockDevice(apply_delay_s=0)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        fast = marks_after_period_post(ws, client, 0.2)
        slow = marks_after_period_post(ws, client, 0.6)

    for interval in intervals_ms(fast)[STEADY_INTERVALS]:
        assert interval == pytest.approx(100, abs=15)
    for interval in intervals_ms(slow)[STEADY_INTERVALS]:
        assert interval == pytest.approx(300, abs=15)


# ---------- Connection ----------

def receive_connection(ws):
    """Connection messages share the socket with marks and statuses; walk to the next one."""
    while True:
        message = ws.receive_json()
        if message["type"] == "connection":
            return message


def test_connection_endpoint_reports_and_sets_the_mock_state():
    client = TestClient(create_app())

    assert client.get("/device/connection").json() == {"type": "connection", "connected": True}

    response = client.post("/device/connection", json={"connected": False})
    assert response.status_code == 200
    assert response.json() == {"type": "connection", "connected": False}
    assert client.get("/device/connection").json()["connected"] is False
    # An unreachable link refuses saves, like the real broken UART would.
    assert client.post("/device/params", json=FULL_PARAMS).status_code == 503


def test_connection_endpoint_rejects_a_non_boolean():
    client = TestClient(create_app())

    assert client.post("/device/connection", json={"connected": "yes"}).status_code == 422
    assert client.post("/device/connection", json={}).status_code == 422


def test_ws_greets_with_the_connection_snapshot_behind_the_status():
    device = MockDevice(apply_delay_s=0)
    device.set_failed(True)
    client = TestClient(create_app(device))

    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "status", "state": "ready", "message": "Устройство готово"}
        assert ws.receive_json() == {"type": "connection", "connected": False}


def test_a_connection_change_is_pushed_to_clients():
    client = TestClient(create_app())

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        assert ws.receive_json() == {"type": "connection", "connected": True}
        # The poller pushes every change, so a disconnect and a reconnect
        # each arrive exactly once — no marks of a broken link in between.
        client.post("/device/connection", json={"connected": False})
        assert receive_connection(ws) == {"type": "connection", "connected": False}
        client.post("/device/connection", json={"connected": True})
        assert receive_connection(ws) == {"type": "connection", "connected": True}


def test_a_failed_mock_holds_the_marks_but_keeps_the_timeline():
    # The link is broken, not the motor: nothing is delivered while failed, but
    # the schedule keeps running, so a reconnect continues the same grid.
    device = MockDevice(params=dict(FULL_PARAMS, period=0.2), apply_delay_s=0)

    device.drain_marks()  # the first mark anchors the phase
    time.sleep(0.22)
    before = device.drain_marks()
    assert len(before) >= 1

    device.set_failed(True)
    time.sleep(0.25)
    assert device.drain_marks() == []  # a broken link delivers nothing

    device.set_failed(False)
    time.sleep(0.12)
    after = device.drain_marks()
    assert len(after) >= 1

    # Delivered marks keep sitting on the half-period grid across the outage.
    for interval in intervals_ms(before + after):
        assert interval % 100 == pytest.approx(0, abs=15)
