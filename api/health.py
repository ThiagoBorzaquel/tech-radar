from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
import json

from api.data import collect_cached

MAX_SNAPSHOT_AGE_SECONDS = 1800


def health_payload(data):
    updated = datetime.fromisoformat(data["updated"].replace("Z", "+00:00"))
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    age_seconds = max(0, int((datetime.now(timezone.utc) - updated).total_seconds()))
    source_status = data.get("sourceStatus") or {}
    active_sources = [
        name for name, state in source_status.items()
        if (state or {}).get("status") in ("ok", "partial")
    ]
    healthy = age_seconds <= MAX_SNAPSHOT_AGE_SECONDS and bool(active_sources)
    degraded = not healthy or bool(data.get("stale")) or any(
        (state or {}).get("status") in ("down", "partial")
        for state in source_status.values()
    )
    return {
        "status": "degraded" if degraded else "ok",
        "updated": data["updated"],
        "ageSeconds": age_seconds,
        "activeSources": active_sources,
        "sourceStatus": source_status,
        "stale": bool(data.get("stale")),
        "staleSections": data.get("staleSections", []),
    }, healthy


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            data = collect_cached()
            payload, healthy = health_payload(data)
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(200 if healthy else 503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=0, s-maxage=300")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            print("Falha na verificação de saúde:", exc)
            body = json.dumps({"status": "down", "error": "Snapshot indisponível"}).encode("utf-8")
            self.send_response(503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
