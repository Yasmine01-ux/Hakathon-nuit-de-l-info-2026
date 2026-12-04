"""Donnees de demonstration : 7 jours d'erreurs + l'incident d'hier a 15h20 (le fameux 'ca a plante hier')."""
import random, uuid
from datetime import datetime, timedelta, timezone
from . import core

BG = [  # source, component, level, message, status, poids
    ("frontend", "ui/CheckoutPage", "ERROR", "TypeError: Cannot read properties of undefined (reading 'length')", None, 5),
    ("frontend", "ui/ProfileForm", "WARN", "Validation failed: email format invalid", None, 6),
    ("backend", "/api/orders", "ERROR", "KeyError: 'customer_id'", 500, 4),
    ("backend", "/api/login", "WARN", "HTTP 401 Unauthorized", 401, 9),
    ("api", "payment-gateway", "ERROR", "Upstream timeout after 5000ms (POST /v1/charges)", 504, 3),
    ("api", "geo-service", "WARN", "HTTP 429 Too Many Requests", 429, 4),
    ("database", "postgres", "ERROR", "deadlock detected: process 4121 waits for ShareLock on transaction 88123", None, 2),
    ("webserver", "nginx", "ERROR", "upstream prematurely closed connection while reading response header", 502, 3),
    ("webserver", "nginx", "WARN", "client intended to send too large body: 10485761 bytes", 413, 2),
]
STACK = {
    "backend": 'Traceback (most recent call last):\n  File "app/routes/orders.py", line 88, in create_order\n    cid = payload["customer_id"]\nKeyError: \'customer_id\'',
    "frontend": "TypeError: Cannot read properties of undefined (reading 'length')\n    at CartSummary (CheckoutPage.jsx:42:18)\n    at renderWithHooks (react-dom.development.js:16305)",
}


def seed(days=7):
    rnd = random.Random(42)
    now = datetime.now(timezone.utc)
    weights = [t[5] for t in BG]
    with core.connect() as c:
        for d in range(days, -1, -1):
            for _ in range(rnd.randint(30, 60)):
                t = (now - timedelta(days=d)).replace(hour=rnd.choice([8, 9, 9, 10, 11, 13, 14, 14, 15, 16, 17, 18, 21]),
                                                      minute=rnd.randrange(60), second=rnd.randrange(60))
                if t > now:
                    continue
                s, comp, lvl, msg, st, _w = rnd.choices(BG, weights)[0]
                core.insert({"level": lvl, "source": s, "component": comp, "message": msg, "http_status": st,
                             "stack_trace": STACK.get(s) if lvl == "ERROR" else None, "service": "shop",
                             "request_id": uuid.uuid4().hex[:16], "endpoint": comp if comp.startswith("/") else None},
                            ts=core.iso(t), conn=c)
        # Incident d'hier : saturation du pool de connexions PostgreSQL
        base = (now - timedelta(days=1)).replace(hour=15, minute=18, second=0, microsecond=0)
        for i in range(70):
            t = base + timedelta(seconds=i * rnd.randint(14, 30))
            rid = uuid.uuid4().hex[:16]
            ep = rnd.choice(["/api/orders", "/api/cart", "/api/products"])
            core.insert({"level": "CRITICAL", "source": "database", "component": "postgres", "request_id": rid,
                         "message": "FATAL: remaining connection slots are reserved for non-replication superuser connections",
                         "service": "shop", "context": {"pool_size": 20, "active": 20, "waiting": rnd.randint(5, 40)}},
                        ts=core.iso(t), conn=c)
            core.insert({"level": "ERROR", "source": "backend", "component": ep, "request_id": rid, "http_status": 500,
                         "message": "OperationalError: could not connect to server: too many clients already",
                         "stack_trace": f'Traceback (most recent call last):\n  File "app/db.py", line 31, in get_conn\n    pool.getconn()\npsycopg2.OperationalError: too many clients already\n  (route {ep})',
                         "service": "shop", "endpoint": ep}, ts=core.iso(t + timedelta(milliseconds=40)), conn=c)
            core.insert({"level": "ERROR", "source": "frontend", "component": "ui/ApiClient", "request_id": rid,
                         "message": f"Request failed: GET {ep} -> 500", "http_status": 500, "service": "shop-web",
                         "context": {"url": ep, "page": "/checkout"}}, ts=core.iso(t + timedelta(milliseconds=95)), conn=c)
