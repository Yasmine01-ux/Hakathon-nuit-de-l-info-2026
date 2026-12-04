import os, tempfile
os.environ["APP_ENV"] = "test"
os.environ["ADMIN_USER"] = "admin"
os.environ["ADMIN_PASSWORD"] = "cafe2sucres"
os.environ["INGEST_KEY"] = "demo-ingest-key"
os.environ["SECRET_KEY"] = "test-only-secret-key"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["SEED_DEMO"] = "1"
from fastapi.testclient import TestClient
from app.main import app

K = {"X-API-Key": "demo-ingest-key"}


def auth(c):
    t = c.post("/api/auth/login", json={"username": "admin", "password": "cafe2sucres"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


def test_all():
    with TestClient(app, raise_server_exceptions=False) as c:
        assert c.get("/health").json() == {"status": "ok"}
        assert c.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code == 401
        assert c.get("/api/errors").status_code == 401
        H = auth(c)
        # seed present + incident d'hier
        st = c.get("/api/stats?range=7d", headers=H).json()
        assert st["total"] > 200 and st["unique"] >= 8 and len(st["histogram"]) > 10
        # ingestion
        assert c.post("/api/ingest", json={"message": "x"}).status_code == 401
        r = c.post("/api/ingest", headers=K, json={"source": "frontend", "component": "ui/Test", "level": "error",
                   "message": "Boom 123", "request_id": "rid-test", "context": {"password": "hunter2", "a": 1}})
        assert r.status_code == 202
        c.post("/api/ingest", headers=K, json=[{"source": "backend", "component": "/x", "message": "Boom 456",
                                                "request_id": "rid-test"}])
        tl = c.get("/api/timeline/rid-test", headers=H).json()
        assert len(tl) == 2 and tl[0]["context"]["password"] == "[masque]"
        assert tl[0]["fingerprint"] != tl[1]["fingerprint"]
        # filtres
        j = c.get("/api/errors?range=1h&q=Boom&source=frontend", headers=H).json()
        assert j["total"] == 1 and j["items"][0]["component"] == "ui/Test"
        # demo: crash -> 500 + log
        r = c.get("/demo/api/crash", headers={"x-request-id": "rid-crash"})
        assert r.status_code == 500 and r.headers["x-request-id"] == "rid-crash"
        tl = c.get("/api/timeline/rid-crash", headers=H).json()
        assert "ZeroDivisionError" in tl[0]["message"] and "Traceback" in tl[0]["stack_trace"]
        c.get("/demo/api/db-error", headers={"x-request-id": "rid-db"})
        tl = c.get("/api/timeline/rid-db", headers=H).json()
        assert {e["source"] for e in tl} == {"database", "backend"}
        c.get("/demo/api/upstream", headers={"x-request-id": "rid-up"})
        assert {e["source"] for e in c.get("/api/timeline/rid-up", headers=H).json()} == {"api", "backend"}
        c.get("/demo/api/forbidden", headers={"x-request-id": "rid-403"})
        assert c.get("/api/timeline/rid-403", headers=H).json()[0]["level"] == "WARN"
        # incidents + regression
        iss = c.get("/api/issues?range=7d", headers=H).json()
        fp = iss[0]["fp"]
        assert c.patch(f"/api/issues/{fp}", headers=H, json={"status": "resolved", "assignee": "Sam"}).status_code == 200
        assert c.get("/api/errors?range=7d&status=resolved", headers=H).json()["total"] == iss[0]["n"]
        c.post("/api/ingest", headers=K, json={"source": iss[0]["source"], "component": iss[0]["component"],
                                               "message": iss[0]["message"]})
        assert c.get("/api/errors?range=7d&status=resolved", headers=H).json()["total"] == 0  # rouvert
        # validations
        assert c.get("/api/errors?since=pas-une-date", headers=H).status_code == 422
        assert c.patch("/api/issues/inconnu", headers=H, json={"status": "open"}).status_code == 404
        assert c.get("/api/errors/1", headers=H).json()["id"] == 1
