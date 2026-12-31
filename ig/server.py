#!/usr/bin/env python3
"""RevGrit Instagram dashboard:  python ig/server.py   then open http://127.0.0.1:8787
A web app over ig.py: connect, create and schedule posts, reels, stories and carousels, reply to comments and DMs,
keyword automations, analytics. It also runs the scheduler (every 30 seconds) and, on a server, hosts the media
Instagram downloads and an MCP endpoint (/mcp) for Claude.
Local: binds 127.0.0.1. Server (e.g. Railway): HOST=0.0.0.0, PUBLIC_URL, DASHBOARD_PASSWORD (required), DASHBOARD_USER (admin ID, default "admin"), IG_DATA."""
import hmac, hashlib, json, os, re, sys, threading, time, traceback, uuid
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import ig, write, carousel, mcp_server

if os.environ.get("RAILWAY_PUBLIC_DOMAIN"):  # on Railway: public address and listen-on-all come from the platform
    os.environ.setdefault("PUBLIC_URL", "https://" + os.environ["RAILWAY_PUBLIC_DOMAIN"])
    os.environ.setdefault("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT") or os.environ.get("IG_PORT") or "8787")  # Railway sets PORT
HOST = os.environ.get("HOST", "127.0.0.1")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
PASSWORD = os.environ.get("DASHBOARD_PASSWORD", "")
ADMIN_ID = os.environ.get("DASHBOARD_USER", "admin")  # the one admin login; set it as a server variable, never in code
WEB, OUT, UPLOADS = ig.HERE / "web", ig.DATA / "out", ig.DATA / "uploads"
MEDIA_NAME = re.compile(r"[0-9a-f]{32}\.(jpg|jpeg|mp4|mov)")
CTYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4", ".mov": "video/quicktime"}
MAX_UPLOAD = 300 * 1024 * 1024
wake = threading.Event()
ROUTES = []


def session_token():
    """Stateless login token derived from the password: changing the password logs everyone out."""
    return hmac.new(PASSWORD.encode(), b"ig-dashboard-session", hashlib.sha256).hexdigest()


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile(pattern + "$"), fn))
        return fn
    return deco


def scheduler():
    while True:
        wake.wait(30)
        wake.clear()
        if os.environ.get("IG_TOKEN"):
            try:
                ig.tick()
            except Exception:
                traceback.print_exc()


def q1(q, key, default=None):
    return q.get(key, [default])[0]


# ---------- account ----------
@route("GET", "/api/status")
def status(q, body):
    out = {"settings": {k: bool(os.environ.get(k)) for k in ig.SETTINGS}, "connected": False, "server": bool(PUBLIC_URL)}
    queue = ig.load_json(ig.QUEUE, [])
    out["queue"] = {s: sum(1 for i in queue if i["status"] == s) for s in ("draft", "pending", "publishing", "done", "failed")}
    out["next"] = sorted((i for i in queue if i["status"] == "pending"), key=lambda i: i["at"])[:5]
    lines = ig.LOG.read_text(encoding="utf-8").splitlines() if ig.LOG.exists() else []
    out["last_run"] = json.loads(lines[-1]) if lines else None
    if os.environ.get("IG_TOKEN"):
        ig.reset_me()
        try:
            out["profile"], out["connected"] = ig.me(), True
            out["quota"] = ig.quota()
        except SystemExit as e:
            out["error"] = str(e)
    return out


@route("GET", "/api/settings")
def get_settings(q, body):
    return {k: (v[:4] + "..." + v[-4:] if len(v) > 12 else "set") if (v := os.environ.get(k)) else "" for k in ig.SETTINGS}


@route("POST", "/api/settings")
def post_settings(q, body):
    for k, v in body.items():
        if k not in ig.SETTINGS:
            raise SystemExit(f"unknown setting {k}")
        ig.set_env(k, v)
    return get_settings(q, body)


@route("POST", "/api/telegram/connect")
def telegram_connect(q, body):
    return ig.connect_telegram()


@route("POST", "/api/refresh-token")
def refresh(q, body):
    return ig.refresh_token()


# ---------- create / queue ----------
@route("POST", "/api/upload")
def upload(q, raw):
    """Raw file body. Saved briefly, pushed to the media host, then deleted."""
    suffix = Path(q1(q, "name", "")).suffix.lower()
    if suffix not in ig.IMAGE_EXT + ig.VIDEO_EXT:
        raise SystemExit("use JPG, PNG, WebP, MP4 or MOV")
    UPLOADS.mkdir(exist_ok=True)
    tmp = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
    tmp.write_bytes(raw)
    try:
        return {"url": ig.upload(tmp), "video": suffix in ig.VIDEO_EXT}
    finally:
        tmp.unlink(missing_ok=True)


@route("POST", "/api/slides")
def slides(q, body):
    name = datetime.now().strftime("%Y%m%d-%H%M%S")
    res = carousel.render({"handle": body.get("handle", ""), "slides": body.get("slides", [])}, OUT / name)
    files = [Path(p) for p in res["slides"]]
    return {"files": [str(p) for p in files], "previews": [f"/out/{name}/{p.name}" for p in files], "warnings": res["warnings"]}


@route("GET", "/api/queue")
def queue(q, body):
    return sorted(ig.load_json(ig.QUEUE, []), key=lambda i: (i["status"] != "draft", i.get("at") or "", i.get("created", "")))


@route("POST", "/api/queue")
def add(q, body):
    """when: "now", "draft", or a local time like 2026-12-10T18:00."""
    when = body.get("when", "draft")
    at = None if when == "draft" else datetime.now().isoformat(timespec="minutes") if when == "now" else when
    item = ig.add_to_queue(body.get("type"), body.get("media") or [], body.get("caption", ""), at)
    if when == "now":
        wake.set()  # publish on the scheduler thread; video processing can take minutes
    return item


@route("POST", r"/api/queue/(\w+)/time")
def set_time(q, body, qid):
    item = ig.set_time(qid, body.get("at"))
    wake.set()
    return item


@route("POST", r"/api/queue/(\w+)/cancel")
def cancel(q, body, qid):
    return ig.cancel(qid)


@route("POST", "/api/run")
def run_now(q, body):
    wake.set()
    return {"ok": True}


# ---------- engage ----------
@route("GET", "/api/comments")
def comments(q, body):
    return ig.open_comments(int(q1(q, "posts", 10)))


@route("POST", r"/api/comments/(\w+)/reply")
def reply(q, body, cid):
    if not body.get("text", "").strip():
        raise SystemExit("reply is empty")
    return ig.api("POST", f"{cid}/replies", message=body["text"])


@route("POST", r"/api/comments/(\w+)/hide")
def hide(q, body, cid):
    return ig.api("POST", cid, hide="true" if body.get("hide", True) else "false")


@route("POST", r"/api/media/(\w+)/comment")
def comment(q, body, mid):
    if not body.get("text", "").strip():
        raise SystemExit("comment is empty")
    return ig.api("POST", f"{mid}/comments", message=body["text"])


@route("GET", "/api/dms")
def dms(q, body):
    return {"me": ig.me()["username"], "conversations": ig.conversations()}


@route("POST", "/api/dms/send")
def dm(q, body):
    return ig.send_dm(str(body.get("to", "")), body.get("text", ""))


@route("GET", "/api/automations")
def get_autos(q, body):
    return ig.load_json(ig.AUTOS, [])


@route("POST", "/api/automations")
def save_autos(q, body):
    return ig.save_rules(body.get("rules"))


# ---------- analyse ----------
@route("GET", "/api/media")
def media(q, body):
    return ig.recent_media(int(q1(q, "n", 25)), q1(q, "insights") == "1")


@route("GET", "/api/stats")
def stats(q, body):
    return ig.account_stats(int(q1(q, "days", 28)))


@route("GET", "/api/discover")
def discover(q, body):
    return ig.discover([h for h in q1(q, "handles", "").split(",") if h.strip()], int(q1(q, "n", 25)))


@route("POST", "/api/login")
def login(q, body):
    id_ok = hmac.compare_digest(str(body.get("user", "")).strip().lower().encode(), ADMIN_ID.lower().encode())
    pw_ok = hmac.compare_digest(str(body.get("password", "")).encode(), PASSWORD.encode())  # both always checked: no hint which one was wrong
    if not (PASSWORD and id_ok and pw_ok):
        time.sleep(1)  # slows guessing
        raise SystemExit("Wrong admin ID or password")
    return {"ok": True}


@route("GET", "/api/mcp-config")
def mcp_config(q, body):
    if not (PASSWORD and PUBLIC_URL):
        raise SystemExit("Claude's online connection is only available on the server")
    return {"command": f'claude mcp add --transport http instagram {PUBLIC_URL}/mcp --header "Authorization: Bearer {session_token()}"'}


@route("GET", "/api/log")
def log(q, body):
    lines = ig.LOG.read_text(encoding="utf-8").splitlines() if ig.LOG.exists() else []
    return [json.loads(l) for l in (lines if q1(q, "all") else lines[-60:])][::-1]


# ---------- writing tools ----------
@route("POST", "/api/check")
def check(q, body):
    return write.check(body.get("caption", ""))


@route("POST", "/api/clean")
def clean(q, body):
    text, report = write.clean(body.get("text", ""))
    return {"text": text, **report, "ai_phrases": write.flags(text)}


@route("POST", "/api/hooks")
def hooks(q, body):
    return sorted((write.score_hook(h) for h in body.get("hooks", []) if h.strip()), key=lambda r: -r["score"])


class Handler(BaseHTTPRequestHandler):
    timeout = 60  # drop stalled connections instead of holding a thread forever

    def log_message(self, *a):
        pass

    def send(self, code, data, ctype="application/json; charset=utf-8", headers=()):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if not any(k == "Cache-Control" for k, _ in headers):
            self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_media(self, f):
        """Public media for Instagram to download. Supports Range requests, which video fetchers use."""
        size, start, end = f.stat().st_size, 0, f.stat().st_size - 1
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        if m and (m[1] or m[2]):
            start, end = (int(m[1]), int(m[2]) if m[2] else size - 1) if m[1] else (max(0, size - int(m[2])), size - 1)
            end = min(end, size - 1)
            if start > end:
                return self.send(416, b"", "text/plain", [("Content-Range", f"bytes */{size}")])
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", CTYPES[f.suffix.lower()])
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        if self.command == "HEAD":
            return
        with f.open("rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0 and (chunk := fh.read(min(1 << 20, left))):
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_GET(self):
        self.dispatch("GET")

    def do_HEAD(self):
        self.dispatch("HEAD")

    def do_POST(self):
        self.dispatch("POST")

    def authed(self):
        if not PASSWORD:
            return True
        cookie = re.search(r"(?:^|;\s*)igs=([0-9a-f]{64})", self.headers.get("Cookie", ""))
        return bool(cookie) and hmac.compare_digest(cookie[1], session_token())

    def dispatch(self, method):
        # Host check blocks DNS-rebinding; the custom header blocks other websites' forms (it forces a CORS preflight we never allow)
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"} | ({urlparse(PUBLIC_URL).netloc} if PUBLIC_URL else set())
        if self.headers.get("Host") not in hosts:
            return self.send(403, {"error": "forbidden host"})
        u = urlparse(self.path)
        if method in ("GET", "HEAD") and u.path.startswith("/media/"):  # public: Instagram fetches these
            name = u.path[7:]
            f = ig.MEDIA / name
            return self.send_media(f) if MEDIA_NAME.fullmatch(name) and f.is_file() else self.send(404, {"error": "not found"})
        if method == "HEAD":
            return self.send(405, b"", "text/plain")
        if not re.fullmatch(r"\d{1,12}", self.headers.get("Content-Length") or "0"):
            return self.send(400, {"error": "bad Content-Length"})
        if u.path == "/mcp":
            return self.mcp(method)
        if method == "GET" and u.path in ("/", "/index.html"):
            return self.send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
        if method == "GET" and re.fullmatch(r"/fonts/Inter-(400|600|800)\.ttf", u.path):  # fixed names: no path traversal
            return self.send(200, (ig.HERE / u.path[1:]).read_bytes(), "font/ttf", (("Cache-Control", "public, max-age=604800"),))
        if method == "GET" and u.path.startswith("/out/"):
            f = (OUT / u.path[5:]).resolve()
            if self.authed() and f.is_file() and f.is_relative_to(OUT.resolve()) and f.suffix == ".jpg":
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, {"error": "not found"})
        if not u.path.startswith("/api/") or self.headers.get("X-Requested-With") != "ig-dashboard":
            return self.send(404 if not u.path.startswith("/api/") else 403, {"error": "not found"})
        if u.path != "/api/login" and not self.authed():
            return self.send(401, {"error": "login required"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            return self.send(413, {"error": "file is over 300 MB"})
        if u.path == "/api/login" and n > 10_000:  # the only body read before login: keep it small
            return self.send(413, {"error": "too large"})
        raw = self.rfile.read(n) if n else b""
        for m, rx, fn in ROUTES:
            if m == method and (mt := rx.match(u.path)):
                try:
                    body = raw if u.path == "/api/upload" else (json.loads(raw) if raw else {})
                    out = fn(parse_qs(u.query), body, *mt.groups())
                    if u.path == "/api/login":
                        cookie = f"igs={session_token()}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000"
                        return self.send(200, out, headers=[("Set-Cookie", cookie + ("; Secure" if PUBLIC_URL.startswith("https") else ""))])
                    return self.send(200, out)
                except SystemExit as e:
                    return self.send(401 if u.path == "/api/login" else 400, {"error": str(e)})
                except Exception as e:
                    traceback.print_exc()
                    return self.send(500, {"error": f"{type(e).__name__}: {e}"})
        self.send(404, {"error": "not found"})

    def mcp(self, method):
        """MCP over HTTP (JSON responses) so Claude can use the server's tools. Bearer token = dashboard session token."""
        if method != "POST":
            return self.send(405, {"error": "use POST"}, headers=[("Allow", "POST")])
        auth = self.headers.get("Authorization", "")
        if not PASSWORD or not hmac.compare_digest(auth.encode(), f"Bearer {session_token()}".encode()):
            return self.send(401, {"error": "unauthorized"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            msg = json.loads(self.rfile.read(n) or b"null")
        except json.JSONDecodeError:
            return self.send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
        if isinstance(msg, list):
            replies = [r for r in map(mcp_server.handle, msg) if r]
            return self.send(200, replies) if replies else self.send(202, b"", "text/plain")
        reply = mcp_server.handle(msg) if isinstance(msg, dict) else None
        return self.send(200, reply) if reply else self.send(202, b"", "text/plain")


def serve():
    ig.load_env()
    if HOST not in ("127.0.0.1", "localhost") and not PASSWORD:
        sys.exit("Refusing to start on a public address without DASHBOARD_PASSWORD: anyone could post to your Instagram.")
    if HOST not in ("127.0.0.1", "localhost") and len(PASSWORD) < 16:
        print("WARNING: DASHBOARD_PASSWORD is under 16 characters. Anyone online can try to guess it: use a longer one.", flush=True)
    threading.Thread(target=scheduler, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    where = PUBLIC_URL or f"http://127.0.0.1:{PORT}"
    print(f"RevGrit Instagram dashboard: {where}  (scheduler runs while this is running)", flush=True)
    if os.environ.get("RAILWAY_ENVIRONMENT") and not os.environ.get("RAILWAY_VOLUME_MOUNT_PATH"):
        print("WARNING: no volume attached. Your token, queue and media will be lost on every redeploy.", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    serve()
