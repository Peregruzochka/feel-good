import httpx
from fastapi.testclient import TestClient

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
    state = response.json()
    assert set(state) == set(FULL_PARAMS)
    # The prototype's starting values are the agreed defaults.
    assert state["period"] == 2.4
    assert state["tail"] == 72


def test_post_params_is_accepted_and_the_device_holds_the_new_state():
    client = TestClient(create_app())
    posted = dict(FULL_PARAMS, period=1.5, beam="FF7A00")

    response = client.post("/device/params", json=posted)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert client.get("/device/state").json() == posted
