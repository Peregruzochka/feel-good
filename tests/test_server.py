import httpx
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
        assert ws.receive_json() == {"type": "status", "state": "sending", "message": "Отправляю настройки на устройство…"}
        assert ws.receive_json() == {"type": "status", "state": "ready", "message": "Настройки отправлены на устройство"}


def test_failing_device_pushes_error_over_ws():
    device = MockDevice(params=dict(FULL_PARAMS), apply_delay_s=0)
    device.set_failed(True)
    client = TestClient(create_app(device))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        response = client.post("/device/params", json=FULL_PARAMS)

        assert response.status_code == 503
        assert ws.receive_json()["state"] == "sending"
        assert ws.receive_json()["state"] == "error"


def test_reconnecting_client_gets_the_last_actual_status():
    device = MockDevice(params=dict(FULL_PARAMS), apply_delay_s=0)
    device.set_failed(True)
    client = TestClient(create_app(device))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the greeting
        client.post("/device/params", json=FULL_PARAMS)
        ws.receive_json()  # sending
        ws.receive_json()  # error
    # The device is still unreachable; a fresh client must not be told "ready".
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["state"] == "error"


def test_post_params_is_accepted_and_the_device_holds_the_new_state():
    client = TestClient(create_app())
    posted = dict(FULL_PARAMS, period=1.5, beam="FF7A00")

    response = client.post("/device/params", json=posted)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert client.get("/device/state").json() == posted
