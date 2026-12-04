"""Cafe-Logs : service de journalisation + API d'administration + demo."""
import hashlib, hmac, json, logging, os, secrets, time, urllib.request, threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import core, errorlog
from .errorlog import ErrorLogMiddleware, ForwardHandler, log_db_error, log_error


APP_ENV = os.environ.get("APP_ENV", "development").lower()

if APP_ENV not in ("development", "test", "production"):
    raise RuntimeError("APP_ENV must be development, test, or production")

if APP_ENV == "production":
    required = ("ADMIN_USER", "ADMIN_PASSWORD", "INGEST_KEY", "SECRET_KEY")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing production environment variables: {', '.join(missing)}")

    if os.environ["ADMIN_PASSWORD"] == "cafe2sucres":
        raise RuntimeError("Default admin password is forbidden in production")
    if os.environ["INGEST_KEY"] == "demo-ingest-key":
        raise RuntimeError("Default ingestion key is forbidden in production")
    if os.environ["SECRET_KEY"] == "change-me-please":
        raise RuntimeError("Default signing key is forbidden in production")

    if len(os.environ["ADMIN_PASSWORD"]) < 16:
        raise RuntimeError("ADMIN_PASSWORD must contain at least 16 characters")
    if len(os.environ["INGEST_KEY"]) < 32 or len(os.environ["SECRET_KEY"]) < 32:
        raise RuntimeError("INGEST_KEY and SECRET_KEY must contain at least 32 characters")

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "cafe2sucres")
INGEST_KEY = os.environ.get("INGEST_KEY", "demo-ingest-key")
SECRET = os.environ.get("SECRET_KEY", "change-me-please").encode()
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "30"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")



@asynccontextmanager
async def lifespan(app):
    core.init_db()
    with core.connect() as c:
        empty = c.execute("SELECT COUNT(*) FROM errors").fetchone()[0] == 0
    if APP_ENV != "production" and empty and os.environ.get("SEED_DEMO", "0") == "1":
        from .seed import seed
        seed()
    core.purge(RETENTION_DAYS)
    h = ForwardHandler(level=logging.ERROR)
    logging.getLogger().addHandler(h)
    yield
    logging.getLogger().removeHandler(h)


app = FastAPI(title="Cafe-Logs", lifespan=lifespan)
app.add_middleware(ErrorLogMiddleware)
if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )


# ---------- authentification ----------
def make_token(user):
    exp = int(time.time()) + 8 * 3600
    sig = hmac.new(SECRET, f"{user}.{exp}".encode(), hashlib.sha256).hexdigest()
    return f"{user}.{exp}.{sig}"


def require_admin(authorization: Optional[str] = Header(None)):
    try:
        scheme, token = (authorization or "").split(" ", 1)
        user, exp, sig = token.rsplit(".", 2)
        good = hmac.new(SECRET, f"{user}.{exp}".encode(), hashlib.sha256).hexdigest()
        if (
            scheme.lower() == "bearer"
            and secrets.compare_digest(user, ADMIN_USER)
            and hmac.compare_digest(sig, good)
            and int(exp) > time.time()
        ):
            return user
    except ValueError:
        pass
    raise HTTPException(401, "Non authentifie")


@app.post("/api/auth/login")
def login(body: dict = Body(...)):
    ok_u = secrets.compare_digest(str(body.get("username", "")), ADMIN_USER)
    ok_p = secrets.compare_digest(str(body.get("password", "")), ADMIN_PASSWORD)
    if not (ok_u and ok_p):
        raise HTTPException(401, "Identifiants invalides")
    return {"token": make_token(ADMIN_USER), "user": ADMIN_USER}


# ---------- ingestion (front, back, SDK, scripts) ----------
@app.post("/api/ingest", status_code=202)
def ingest(body=Body(...), x_api_key: Optional[str] = Header(None)):
    if not x_api_key or not secrets.compare_digest(x_api_key, INGEST_KEY):
        raise HTTPException(401, "Cle d'ingestion invalide")
    items = body if isinstance(body, list) else [body]
    if len(items) > 100 or not all(isinstance(i, dict) for i in items):
        raise HTTPException(422, "Envoyer un objet ou une liste de 100 objets maximum")
    with core.connect() as c:
        ids = [core.insert(i, conn=c) for i in items]
    return {"accepted": len(ids)}


# ---------- ingestion publique du navigateur ----------
BROWSER_MAX_BYTES = 16 * 1024
BROWSER_RATE_LIMIT = 30
BROWSER_WINDOW = 60

_browser_hits = {}
_browser_lock = threading.Lock()
_browser_last_cleanup = 0


def browser_rate_limited(ip):
    global _browser_last_cleanup

    now = time.monotonic()

    with _browser_lock:
        # Nettoyage periodique des anciennes adresses IP
        if now - _browser_last_cleanup > 60:
            for address in list(_browser_hits):
                recent = [
                    t for t in _browser_hits[address]
                    if now - t < BROWSER_WINDOW
                ]
                if recent:
                    _browser_hits[address] = recent
                else:
                    del _browser_hits[address]

            _browser_last_cleanup = now

        hits = [
            t for t in _browser_hits.get(ip, [])
            if now - t < BROWSER_WINDOW
        ]

        if len(hits) >= BROWSER_RATE_LIMIT:
            _browser_hits[ip] = hits
            return True

        hits.append(now)
        _browser_hits[ip] = hits
        return False


@app.post("/api/ingest/browser", status_code=202)
async def ingest_browser(request: Request):
    ip = request.client.host if request.client else "unknown"

    if browser_rate_limited(ip):
        raise HTTPException(
            429,
            "Too many browser log requests",
            headers={"Retry-After": "60"}
        )

    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > BROWSER_MAX_BYTES:
                raise HTTPException(413, "Payload too large")
        except ValueError:
            raise HTTPException(400, "Invalid Content-Length")

    raw = bytearray()

    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > BROWSER_MAX_BYTES:
            raise HTTPException(413, "Payload too large")

    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON")

    if not isinstance(payload, dict):
        raise HTTPException(422, "Expected one JSON object")

    # Le serveur impose la source, le navigateur ne peut pas la choisir.
    payload["source"] = "frontend"

    with core.connect() as c:
        core.insert(payload, conn=c)

    return {"accepted": 1}


# ---------- consultation ----------
RANGES = {"15m": 0.25, "1h": 1, "3h": 3, "24h": 24, "7d": 168, "30d": 720}


def params(range: str = "24h", since: Optional[str] = None, until: Optional[str] = None,
           level: Optional[str] = None, source: Optional[str] = None, component: Optional[str] = None,
           service: Optional[str] = None, q: Optional[str] = None, status: Optional[str] = None):
    try:
        t1 = core.parse_iso(until) if until else datetime.now(timezone.utc)
        t0 = core.parse_iso(since) if since else t1 - timedelta(hours=RANGES.get(range, 24))
    except ValueError:
        raise HTTPException(422, "Date invalide (format ISO 8601)")
    if t0 >= t1:
        raise HTTPException(422, "'since' doit preceder 'until'")
    return {"since": core.iso(t0), "until": core.iso(t1 + timedelta(seconds=1)), "level": level, "source": source,
            "component": component, "service": service, "q": q, "status": status}


@app.get("/api/errors")
def api_errors(p=Depends(params), limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
               _=Depends(require_admin)):
    total, rows = core.list_errors(p, limit, offset)
    return {"total": total, "items": rows}


@app.get("/api/errors/{eid}")
def api_error(eid: int, _=Depends(require_admin)):
    row = core.get_error(eid)
    if not row:
        raise HTTPException(404, "Erreur introuvable")
    return row


@app.get("/api/stats")
def api_stats(p=Depends(params), _=Depends(require_admin)):
    return core.stats(p)


@app.get("/api/issues")
def api_issues(p=Depends(params), _=Depends(require_admin)):
    return core.issues(p)


@app.patch("/api/issues/{fp}")
def api_issue(fp: str, body: dict = Body(...), _=Depends(require_admin)):
    if body.get("status") not in (None, "open", "resolved"):
        raise HTTPException(422, "status doit valoir open ou resolved")
    if not core.set_issue(fp, body.get("status"), body.get("assignee")):
        raise HTTPException(404, "Incident introuvable")
    return {"ok": True}


@app.get("/api/timeline/{rid}")
def api_timeline(rid: str, _=Depends(require_admin)):
    return core.timeline(rid)


@app.get("/api/components")
def api_components(_=Depends(require_admin)):
    return core.components()


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- demo : provoque de vraies erreurs a plusieurs niveaux ----------
if APP_ENV != "production":
    @app.get("/demo/api/ok")
    def demo_ok():
        return {"ok": True}


    @app.get("/demo/api/crash")
    def demo_crash():
        return {"ratio": 1 / int("0")}  # ZeroDivisionError -> middleware -> HTTP 500


    @app.get("/demo/api/db-error")
    def demo_db():
        import sqlite3
        sql = "SELECT * FROM commandes WHERE client_id = 42"
        try:
            with core.connect() as c:
                c.execute(sql)
        except sqlite3.Error as exc:
            log_db_error(exc, sql)
            raise HTTPException(500, "Base de donnees indisponible")


    @app.get("/demo/api/upstream")
    def demo_upstream():
        url = "http://127.0.0.1:9/v1/charges"
        try:
            urllib.request.urlopen(url, timeout=2)
        except Exception as exc:
            log_error("api", "payment-gateway", f"{type(exc).__name__}: {exc}", context={"url": url})
            raise HTTPException(502, "Service de paiement injoignable")


    @app.get("/demo/api/forbidden")
    def demo_forbidden():
        raise HTTPException(403, "Acces refuse")

    @app.get("/demo")
    def demo_page():
        return FileResponse(os.path.join(STATIC, "demo.html"))


@app.get("/")
def home():
    return FileResponse(os.path.join(STATIC, "index.html"))

if APP_ENV == "production":
    @app.get("/static/demo.html", include_in_schema=False)
    def block_demo_asset():
        raise HTTPException(404, "Not found")

app.mount("/static", StaticFiles(directory=STATIC), name="static")
