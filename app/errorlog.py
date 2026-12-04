"""Capture cote serveur (processus du service lui-meme) : middleware, handler logging, helper SQL."""
import contextvars, logging, sys, traceback, uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from . import core

request_id_var = contextvars.ContextVar("request_id", default=None)
SERVICE = "cafe-logs-demo"


def log_error(source, component, message, level="ERROR", **kw):
    """Ne leve jamais : un probleme de journalisation ne doit pas casser l'application."""
    try:
        core.insert({"source": source, "component": component, "message": message, "level": level,
                     "service": SERVICE, "request_id": kw.pop("request_id", None) or request_id_var.get(), **kw})
    except Exception as exc:  # noqa
        print(f"[errorlog] insertion impossible: {exc}", file=sys.stderr)


def log_db_error(exc, query, component="sqlite"):
    log_error("database", component, f"{type(exc).__name__}: {exc}", stack_trace=traceback.format_exc(),
              context={"query": query})


class ErrorLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request_id_var.set(rid)
        path = request.url.path
        try:
            response = await call_next(request)
        except Exception as exc:
            route = request.scope.get("route")
            log_error("backend", getattr(route, "path", path), f"{type(exc).__name__}: {exc}",
                      stack_trace=traceback.format_exc(), http_status=500, endpoint=f"{request.method} {path}",
                      context={"query": str(request.url.query)} if request.url.query else None)
            return JSONResponse({"detail": "Erreur interne", "request_id": rid}, 500, headers={"X-Request-ID": rid})
        response.headers["X-Request-ID"] = rid
        if response.status_code >= 400 and not path.startswith("/api/"):
            route = request.scope.get("route")
            sev = "ERROR" if response.status_code >= 500 else "WARN"
            log_error("backend", getattr(route, "path", path), f"HTTP {response.status_code}", level=sev,
                      http_status=response.status_code, endpoint=f"{request.method} {path}")
        return response


class ForwardHandler(logging.Handler):
    """Envoie vers le service tout log >= ERROR emis via le module logging."""
    def emit(self, record):
        if record.name.startswith(("errorlog", "uvicorn.access")):
            return
        stack = "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else None
        log_error("backend", record.name, record.getMessage(), level="CRITICAL" if record.levelno >= 50 else "ERROR",
                  stack_trace=stack)
