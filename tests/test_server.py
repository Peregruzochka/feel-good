import httpx
from fastapi.testclient import TestClient

from app.backend.runner import start_server
from app.backend.server import create_app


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
