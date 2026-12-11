import pytest
from app import create_app


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "t.db")).test_client()


def post(c, pid="p1", **body):
    return c.post(f"/api/patients/{pid}/symptoms", json=body)


def test_valid_entry_returns_201(client):
    r = post(client, description="  Headache ", severity=5)
    assert r.status_code == 201
    assert r.json["log"]["description"] == "Headache"
    assert "message" in r.json


@pytest.mark.parametrize("body", [
    {"description": "", "severity": 5},
    {"description": "   ", "severity": 5},
    {"severity": 5},
    {"description": 123, "severity": 5},
    {"description": "x" * 501, "severity": 5},
    {"description": "ok", "severity": 0},
    {"description": "ok", "severity": 11},
    {"description": "ok", "severity": "5"},
    {"description": "ok", "severity": 5.5},
    {"description": "ok", "severity": True},
    {"description": "ok"},
])
def test_invalid_entries_return_400(client, body):
    r = post(client, **body)
    assert r.status_code == 400 and r.json["error"]


def test_bad_json_and_bad_patient_id(client):
    assert client.post("/api/patients/p1/symptoms", data="nope", content_type="application/json").status_code == 400
    assert client.post("/api/patients/p1/symptoms", json=[1]).status_code == 400
    assert post(client, pid="bad id!", description="a", severity=1).status_code in (400, 404)


def test_list_sorted_unique_and_per_patient(client):
    for i in range(6):
        post(client, description=f"s{i}", severity=i + 1)
    post(client, pid="other", description="x", severity=3)
    logs = client.get("/api/patients/p1/symptoms").json["logs"]
    ts = [l["timestamp"] for l in logs]
    assert len(logs) == 6 and ts == sorted(ts) and len(set(ts)) == 6
    assert [l["description"] for l in logs] == [f"s{i}" for i in range(6)]
    assert client.get("/api/patients/nobody/symptoms").json["logs"] == []


def test_trend_averages_today(client):
    post(client, description="a", severity=4)
    post(client, description="b", severity=8)
    pts = client.get("/api/patients/p1/trend").json["points"]
    assert len(pts) == 1 and pts[0]["average"] == 6.0 and pts[0]["count"] == 2
