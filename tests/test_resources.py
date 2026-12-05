import sys

from app.resources import data_root, icon_path, static_dir


def test_dev_run_resolves_data_next_to_the_app_package():
    root = data_root()
    assert root.name == "app"
    # The real files sit where dev serving and the icon loader will look.
    assert (static_dir() / "index.html").exists()
    assert icon_path().exists()


def test_frozen_run_resolves_data_inside_the_bundle(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "C:\\unpacked", raising=False)

    assert data_root().name == "app"
    assert str(data_root()).startswith("C:\\unpacked")
    assert static_dir() == data_root() / "static"
    assert icon_path() == data_root() / "assets" / "icon.png"
