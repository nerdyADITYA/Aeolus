"""Read-only demo mode (Aditya): an empty data folder is filled from the seed, reads work, every change is refused."""
import json

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.core.demo import seed_data_dir
from app.db.models import Base, Site
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def _make_site(folder, name, lat):
    """One seeded site: a real SQLite file with a Site row (status 'error' so no model files are needed) plus a marker file."""
    (folder / "site").mkdir(parents=True)
    eng = create_engine(f"sqlite:///{folder / 'windkraft.db'}")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(Site(id=1, name=name, latitude=lat, longitude=72.0, local_tz="Asia/Kolkata", turbine_name="t", status="error", status_message="x"))
        s.commit()
    eng.dispose()
    (folder / "site" / "marker.txt").write_text(name)


@pytest.fixture
def demo(tmp_path, monkeypatch):
    seed = tmp_path / "seed"
    _make_site(seed / "sites" / "alpha", "Alpha", 23.0)
    _make_site(seed / "sites" / "beta", "Beta", 22.0)
    (seed / "sites.json").write_text(json.dumps([{"slug": "alpha", "name": "Alpha", "latitude": 23.0, "longitude": 72.0},
                                                 {"slug": "beta", "name": "Beta", "latitude": 22.0, "longitude": 72.0}]))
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
    assert (settings.data_dir / "sites" / "alpha" / "site" / "marker.txt").read_text() == "Alpha"
    assert demo.get("/api/health").json()["demo"] is True


def test_each_request_reads_the_site_it_asks_for_and_defaults_to_the_first(demo):
    assert [s["slug"] for s in demo.get("/api/sites").json()] == ["alpha", "beta"]
    assert demo.get("/api/site").json()["name"] == "Alpha"                       # no ?site= -> the default (first) site
    assert demo.get("/api/site?site=beta").json()["name"] == "Beta"
    assert demo.get("/api/site?site=alpha").json()["name"] == "Alpha"            # switching back: nothing is cached across requests
    assert demo.get("/api/site?site=beta").json()["latitude"] == 22.0


@pytest.mark.parametrize("slug", ["gamma", "../alpha", "..%2Fbeta", ""])
def test_an_unlisted_site_falls_back_to_the_default(demo, slug):
    assert demo.get("/api/site", params={"site": slug}).json()["name"] == "Alpha"


@pytest.mark.parametrize("method, path", [("PUT", "/api/site"), ("PATCH", "/api/site"), ("POST", "/api/site/forecast"),
                                          ("POST", "/api/site/data/refresh"), ("PUT", "/api/site?site=beta")])
def test_every_change_is_refused_with_a_clear_message(demo, method, path):
    r = demo.request(method, path, json={})
    assert r.status_code == 403 and "read-only" in r.json()["detail"]


def test_existing_data_is_never_overwritten_by_the_seed(demo):
    marker = settings.data_dir / "sites" / "alpha" / "site" / "marker.txt"
    marker.write_text("changed")
    assert seed_data_dir() is False
    assert marker.read_text() == "changed"


def test_sites_list_is_empty_outside_demo_mode(demo, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    assert demo.get("/api/sites").json() == []
