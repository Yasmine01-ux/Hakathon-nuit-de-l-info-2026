"""SDK Python (stdlib uniquement) pour brancher n'importe quelle appli FastAPI/Starlette sur Cafe-Logs.

    from errorlog_sdk import install
    import os

    install(
        app,
        url="http://cafe-logs:8000",
        key=os.environ["CAFE_LOGS_INGEST_KEY"],
        service="shop-api"
)

Capte : exceptions non gerees (500 + stack trace), reponses HTTP >= 400, logging.error(...).
Hors-ligne ou en panne, le SDK ne casse jamais l'application hote.
"""
import contextvars, json, logging, os, threading, traceback, urllib.request, uuid

_rid = contextvars.ContextVar("errorlog_rid", default=None)


class Client:
    def __init__(self, url, key, service="backend", timeout=2.0, sync=False):
        self.endpoint, self.key, self.service, self.timeout, self.sync = url.rstrip("/") + "/api/ingest", key, service, timeout, sync

    def send(self, source, component, message, level="ERROR", **kw):
        rec = {"source": source, "component": component, "message": message, "level": level,
               "service": self.service, "request_id": kw.pop("request_id", None) or _rid.get(), **kw}
        (self._post if self.sync else lambda r: threading.Thread(target=self._post, args=(r,), daemon=True).start())(rec)

    def _post(self, rec):
        try:
            req = urllib.request.Request(self.endpoint, json.dumps(rec, default=str).encode(),
                                         {"Content-Type": "application/json", "X-API-Key": self.key})
            urllib.request.urlopen(req, timeout=self.timeout).close()
        except Exception:
            pass

    def db_error(self, exc, query=None, component="database"):
        """A appeler dans un except autour de vos requetes SQL."""
        self.send("database", component, f"{type(exc).__name__}: {exc}", stack_trace=traceback.format_exc(),
                  context={"query": query} if query else None)


class _Handler(logging.Handler):
    def __init__(self, client):
        super().__init__(logging.ERROR)
        self.client = client

    def emit(self, r):
        stack = "".join(traceback.format_exception(*r.exc_info)) if r.exc_info else None
        self.client.send("backend", r.name, r.getMessage(), "CRITICAL" if r.levelno >= 50 else "ERROR", stack_trace=stack)


def install(app, url, key=None, service="backend", sync=False):
    key = key or os.environ.get("CAFE_LOGS_INGEST_KEY")
    if not key:
        raise ValueError("Missing ingestion key: set CAFE_LOGS_INGEST_KEY")

    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.responses import JSONResponse
    client = Client(url, key, service, sync=sync)

    class Mw(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
            _rid.set(rid)
            ep = f"{request.method} {request.url.path}"
            try:
                resp = await call_next(request)
            except Exception as exc:
                route = request.scope.get("route")
                client.send("backend", getattr(route, "path", request.url.path), f"{type(exc).__name__}: {exc}",
                            stack_trace=traceback.format_exc(), http_status=500, endpoint=ep)
                return JSONResponse({"detail": "Erreur interne", "request_id": rid}, 500, headers={"X-Request-ID": rid})
            resp.headers["X-Request-ID"] = rid
            if resp.status_code >= 400:
                route = request.scope.get("route")
                client.send("backend", getattr(route, "path", request.url.path), f"HTTP {resp.status_code}",
                            "ERROR" if resp.status_code >= 500 else "WARN", http_status=resp.status_code, endpoint=ep)
            return resp

    app.add_middleware(Mw)
    logging.getLogger().addHandler(_Handler(client))
    return client
