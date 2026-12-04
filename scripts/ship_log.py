#!/usr/bin/env python3
"""Envoie les erreurs d'un fichier de log (Nginx, Apache...) vers Cafe-Logs, en continu.

  python scripts/ship_log.py /var/log/nginx/error.log --url http://localhost:8000 --key demo-ingest-key
Une ligne Nginx : 2026/12/03 10:15:42 [error] 29#29: *14 connect() failed ... , client: 1.2.3.4
"""
import argparse, json, os, re, time, urllib.request, sys

LINE = re.compile(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) \[(\w+)\] \d+#\d+: (?:\*\d+ )?(.*)$")
LEVEL = {"warn": "WARN", "error": "ERROR", "crit": "CRITICAL", "alert": "CRITICAL", "emerg": "CRITICAL"}


def parse(line):
    m = LINE.match(line.strip())
    if not m or m.group(2) not in LEVEL:
        return None
    return {"source": "webserver", "component": "nginx", "level": LEVEL[m.group(2)], "message": m.group(3)[:1500],
            "service": "nginx", "context": {"log_time": m.group(1)}}


def post(url, key, rec):
    req = urllib.request.Request(url.rstrip("/") + "/api/ingest", json.dumps(rec).encode(),
                                 {"Content-Type": "application/json", "X-API-Key": key})
    urllib.request.urlopen(req, timeout=3).close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file"); ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--key", default=None); ap.add_argument("--from-start", action="store_true")
    a = ap.parse_args()
    key = a.key or os.environ.get("CAFE_LOGS_INGEST_KEY")
    if not key:
        ap.error("Missing ingestion key: use --key or set CAFE_LOGS_INGEST_KEY")
    with open(a.file, errors="replace") as f:
        if not a.from_start:
            f.seek(0, 2)
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.5)
                continue
            rec = parse(line)
            if rec:
                try:
                    post(a.url, key, rec)
                except Exception as e:
                    print("envoi impossible:", e)
