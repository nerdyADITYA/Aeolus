"""Read-only demo mode (Aditya): an empty data folder is filled from the seed, reads work, every change is refused."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.core.demo import seed_data_dir


@pytest.fixture
def demo(tmp_path, monkeypatch):
    seed = tmp_path / "seed"
    (seed / "site").mkdir(parents=True)
    (seed / "windkraft.db").write_bytes(b"")                     # an empty file is a valid empty SQLite database
    (seed / "site" / "marker.txt").write_text("prepared")
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    monkeypatch.setattr(settings, "models_dir", tmp_path / "models")
    monkeypatch.setattr(settings, "reports_dir", tmp_path / "reports")
    monkeypatch.setattr(settings, "seed_dir", seed)
    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(settings, "rate_limit_per_min", 0)
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_empty_data_folder_is_filled_from_the_seed_and_health_reports_demo(demo):
    assert (settings.data_dir / "site" / "marker.txt").read_text() == "prepared"
    assert demo.get("/api/health").json()["demo"] is True
    assert demo.get("/api/site").json() == {"configured": False}              # reads still work


@pytest.mark.parametrize("method, path", [("PUT", "/api/site"), ("PATCH", "/api/site"), ("POST", "/api/site/forecast"),
                                          ("POST", "/api/site/data/refresh")])
def test_every_change_is_refused_with_a_clear_message(demo, method, path):
    r = demo.request(method, path, json={})
    assert r.status_code == 403 and "read-only" in r.json()["detail"]


def test_existing_data_is_never_overwritten_by_the_seed(demo):
    (settings.data_dir / "site" / "marker.txt").write_text("changed")
    assert seed_data_dir() is False
    assert (settings.data_dir / "site" / "marker.txt").read_text() == "changed"
