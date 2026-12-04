"""Service de journalisation : normalisation, empreinte, stockage SQLite, requetes."""
import hashlib, json, os, re, sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

DB_PATH = os.environ.get("DB_PATH", "data/errors.db")
LEVELS = ("WARN", "ERROR", "CRITICAL")
SENSITIVE = re.compile(r"pass|token|secret|authorization|cookie|api[-_]?key", re.I)
# Masquage des secrets présents directement dans les textes
SECRET_VALUE = re.compile(
    r"""(?ix)
    \b
    (password|passwd|pwd|token|access_token|refresh_token|
     client_secret|secret|api[-_]?key|cookie|set-cookie)
    \b
    (\s*[:=]\s*)
    ("[^"]*"|'[^']*'|[^\s,;&]+)
    """
)

AUTH_VALUE = re.compile(
    r"(?i)\b(authorization\s*[:=]\s*)(?:(?:bearer|basic)\s+)?[^\s,;]+"
)

BEARER_VALUE = re.compile(
    r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]+"
)


def scrub_text(value):
    if not isinstance(value, str):
        return value

    value = AUTH_VALUE.sub(r"\1[masque]", value)
    value = SECRET_VALUE.sub(r"\1\2[masque]", value)
    value = BEARER_VALUE.sub(r"\1 [masque]", value)
    return value

SCHEMA = """
CREATE TABLE IF NOT EXISTS errors(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL, level TEXT NOT NULL, source TEXT NOT NULL,
  service TEXT, component TEXT NOT NULL, message TEXT NOT NULL,
  stack_trace TEXT, request_id TEXT, http_status INTEGER, endpoint TEXT,
  user_id TEXT, context TEXT, fingerprint TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_ts ON errors(ts);
CREATE INDEX IF NOT EXISTS ix_fp ON errors(fingerprint);
CREATE INDEX IF NOT EXISTS ix_rid ON errors(request_id);
CREATE TABLE IF NOT EXISTS issues(
  fingerprint TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'open',
  assignee TEXT, updated_at TEXT);
"""


@contextmanager
def connect():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as c:
        c.executescript(SCHEMA)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def now_iso():
    return iso(datetime.now(timezone.utc))


def parse_iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def fingerprint(source, component, message):
    """Regroupe les erreurs identiques : nombres, ids et uuid sont neutralises."""
    m = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "<uuid>", message.lower())
    m = re.sub(r"0x[0-9a-f]+", "<hex>", m)
    m = re.sub(r"\d+", "<n>", m)[:200]
    return hashlib.sha1(f"{source}|{component}|{m}".encode()).hexdigest()[:12]


def scrub(obj):
    if isinstance(obj, dict):
        return {
            k: ("[masque]" if SENSITIVE.search(str(k)) else scrub(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [scrub(v) for v in obj[:50]]
    if isinstance(obj, str):
        return scrub_text(obj)
    return obj


def _s(v, n):
    return None if v is None else str(v)[:n]


def insert(rec, ts=None, conn=None):
    """Insere une erreur. Rouvre l'incident s'il avait ete marque resolu (regression)."""
    level = str(rec.get("level", "ERROR")).upper()
    level = level if level in LEVELS else "ERROR"
    source = (_s(rec.get("source"), 30) or "backend").lower()
    component = scrub_text(_s(rec.get("component"), 200) or "inconnu")
    message = scrub_text(_s(rec.get("message"), 2000) or "(message vide)")
    status = rec.get("http_status")
    status = status if isinstance(status, int) and 100 <= status <= 599 else None
    ctx = rec.get("context")
    ctx = json.dumps(scrub(ctx), default=str)[:10000] if ctx else None

    service = scrub_text(_s(rec.get("service"), 80))
    stack_trace = scrub_text(_s(rec.get("stack_trace"), 20000))
    endpoint = scrub_text(_s(rec.get("endpoint"), 300))
    user_id = scrub_text(_s(rec.get("user_id"), 80))

    fp = fingerprint(source, component, message)

    row = (ts or now_iso(), level, source, service, component, message,
           stack_trace, _s(rec.get("request_id"), 80), status,
           endpoint, user_id, ctx, fp)

    def run(c):
        cur = c.execute("INSERT INTO errors(ts,level,source,service,component,message,stack_trace,"
                        "request_id,http_status,endpoint,user_id,context,fingerprint) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
        c.execute("UPDATE issues SET status='open', updated_at=? WHERE fingerprint=? AND status='resolved'",
                  (row[0], fp))
        return cur.lastrowid

    if conn is not None:
        return run(conn)
    with connect() as c:
        return run(c)


def purge(days):
    with connect() as c:
        cut = iso(datetime.now(timezone.utc) - timedelta(days=days))
        return c.execute("DELETE FROM errors WHERE ts<?", (cut,)).rowcount


# ---------- requetes ----------
FROM = "FROM errors e LEFT JOIN issues i ON i.fingerprint=e.fingerprint"


def _where(p):
    w, a = ["e.ts>=?", "e.ts<=?"], [p["since"], p["until"]]
    for k in ("level", "source", "component", "service"):
        if p.get(k):
            w.append(f"e.{k}=?")
            a.append(p[k])
    if p.get("q"):
        like = f"%{p['q']}%"
        w.append("(e.message LIKE ? OR e.component LIKE ? OR e.endpoint LIKE ? OR e.request_id LIKE ? "
                 "OR e.stack_trace LIKE ?)")
        a += [like] * 5
    if p.get("status"):
        w.append("COALESCE(i.status,'open')=?")
        a.append(p["status"])
    return " AND ".join(w), a


def _row(r):
    d = dict(r)
    if d.get("context"):
        try:
            d["context"] = json.loads(d["context"])
        except ValueError:
            pass
    return d


def list_errors(p, limit=50, offset=0):
    w, a = _where(p)
    with connect() as c:
        total = c.execute(f"SELECT COUNT(*) {FROM} WHERE {w}", a).fetchone()[0]
        rows = c.execute(f"SELECT e.*, COALESCE(i.status,'open') AS status {FROM} WHERE {w} "
                         "ORDER BY e.ts DESC, e.id DESC LIMIT ? OFFSET ?", a + [limit, offset]).fetchall()
    return total, [_row(r) for r in rows]


def get_error(eid):
    with connect() as c:
        r = c.execute(f"SELECT e.*, COALESCE(i.status,'open') AS status, i.assignee {FROM} WHERE e.id=?",
                      (eid,)).fetchone()
    return _row(r) if r else None


def timeline(rid):
    with connect() as c:
        rows = c.execute("SELECT * FROM errors WHERE request_id=? ORDER BY ts, id", (rid,)).fetchall()
    return [_row(r) for r in rows]


BUCKETS = [60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 21600, 43200, 86400]


def stats(p):
    w, a = _where(p)
    t0, t1 = parse_iso(p["since"]).timestamp(), parse_iso(p["until"]).timestamp()
    width = next((b for b in BUCKETS if (t1 - t0) / b <= 48), BUCKETS[-1])
    with connect() as c:
        k = c.execute(f"SELECT COUNT(*) n, COUNT(DISTINCT e.fingerprint) u, "
                      f"COUNT(DISTINCT CASE WHEN COALESCE(i.status,'open')='open' THEN e.fingerprint END) o "
                      f"{FROM} WHERE {w}", a).fetchone()

        def by(col):
            return [dict(r) for r in c.execute(
                f"SELECT e.{col} AS k, COUNT(*) n {FROM} WHERE {w} GROUP BY e.{col} ORDER BY n DESC LIMIT 10", a)]

        tss = [r[0] for r in c.execute(f"SELECT e.ts {FROM} WHERE {w} LIMIT 100000", a)]
        comps = [dict(r) for r in c.execute(
            f"SELECT e.component k, e.source s, COUNT(*) n {FROM} WHERE {w} "
            "GROUP BY e.component, e.source ORDER BY n DESC LIMIT 8", a)]
        last = c.execute(f"SELECT MAX(e.ts) {FROM} WHERE {w}", a).fetchone()[0]
        by_source, by_level = by("source"), by("level")
    counts = {}
    for ts in tss:
        b = int(parse_iso(ts).timestamp() // width) * width
        counts[b] = counts.get(b, 0) + 1
    start = int(t0 // width) * width
    hist = [{"t": iso(datetime.fromtimestamp(b, timezone.utc)), "n": counts.get(b, 0)}
            for b in range(start, int(t1) + 1, width)]
    return {"total": k["n"], "unique": k["u"], "open_unique": k["o"], "last_ts": last,
            "bucket_seconds": width, "histogram": hist, "by_source": by_source,
            "by_level": by_level, "top_components": comps}


def issues(p, limit=100):
    w, a = _where(p)
    with connect() as c:
        groups = c.execute(
            f"SELECT e.fingerprint fp, e.source, e.component, COUNT(*) n, MIN(e.ts) first_seen, "
            f"MAX(e.ts) last_seen, MAX(e.id) last_id, COALESCE(i.status,'open') status, i.assignee "
            f"{FROM} WHERE {w} GROUP BY e.fingerprint ORDER BY n DESC LIMIT ?", a + [limit]).fetchall()
        out = []
        for g in groups:
            d = dict(g)
            m = c.execute("SELECT message, level, http_status FROM errors WHERE id=?", (d["last_id"],)).fetchone()
            d.update(message=m["message"], level=m["level"], http_status=m["http_status"])
            out.append(d)
    return out


def set_issue(fp, status=None, assignee=None):
    with connect() as c:
        if not c.execute("SELECT 1 FROM errors WHERE fingerprint=? LIMIT 1", (fp,)).fetchone():
            return False
        c.execute("INSERT OR IGNORE INTO issues(fingerprint) VALUES(?)", (fp,))
        if status in ("open", "resolved"):
            c.execute("UPDATE issues SET status=? WHERE fingerprint=?", (status, fp))
        if assignee is not None:
            c.execute("UPDATE issues SET assignee=? WHERE fingerprint=?", (assignee[:80] or None, fp))
        c.execute("UPDATE issues SET updated_at=? WHERE fingerprint=?", (now_iso(), fp))
    return True


def components():
    with connect() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT component FROM errors ORDER BY 1 LIMIT 500")]
