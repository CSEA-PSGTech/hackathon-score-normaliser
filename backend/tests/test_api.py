"""API tests — no real MongoDB (mongomock), no external data."""
import io
import json
import pytest
import mongomock
from werkzeug.datastructures import MultiDict

import app.store as store


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(store, "MongoClient", mongomock.MongoClient)
    from app import create_app
    flask_app = create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as c:
        yield c


def _token(c):
    r = c.post("/api/login", json={"username": "admin", "password": "compute50"})
    assert r.status_code == 200
    return r.get_json()["token"]


def test_health(client):
    r = client.get("/api/healthz")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_login_bad(client):
    assert client.post("/api/login", json={"username": "x", "password": "y"}).status_code == 401


def test_requires_token(client):
    assert client.get("/api/events").status_code == 401


def test_normalize_flow(client):
    tok = _token(client)
    hdr = {"Authorization": f"Bearer {tok}"}
    criteria = [{"name": "Innovation", "type": "adder", "weight": 1, "min_score": 0, "max_score": 20},
                {"name": "Impact", "type": "adder", "weight": 1, "min_score": 0, "max_score": 20}]
    sheet = "Team Name,Innovation (20),Impact (20)\nAlpha,15,18\nBeta,10,12\nGamma,8,20\n"
    d = MultiDict()
    for k, v in [("criteria", json.dumps(criteria)), ("method", "zscore"), ("agg", "mean"),
                 ("topk", "3"), ("source", "upload"), ("event", "Test Event")]:
        d.add(k, v)
    d.add("sheets", (io.BytesIO(sheet.encode()), "JudgeX.csv"))
    r = client.post("/api/normalize", data=d, content_type="multipart/form-data", headers=hdr)
    assert r.status_code == 200
    body = r.get_json()
    assert body["saved_id"] and body["result"]["meta"]["event"] == "Test Event"
    assert body["result"]["ranking"][0]["team_name"] in {"Alpha", "Gamma"}

    rid = body["saved_id"]
    assert client.get("/api/events", headers=hdr).status_code == 200
    assert any(x["event"] == "Test Event" for x in client.get("/api/events", headers=hdr).get_json()["runs"])
    assert client.get(f"/api/events/{rid}", headers=hdr).status_code == 200
    exp = client.get(f"/api/events/{rid}/export", headers=hdr)
    assert exp.status_code == 200 and len(exp.get_data()) > 2000
    assert client.delete(f"/api/events/{rid}", headers=hdr).status_code == 200
    assert store._coll.count_documents({}) == 0
