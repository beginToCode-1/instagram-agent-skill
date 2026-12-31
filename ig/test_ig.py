"""Offline self-check (no network, no token): python ig/test_ig.py
Covers the engine, the dashboard server over real HTTP, and the MCP server over its real stdio protocol."""
import http.client as http_client
import hashlib, io, json, os, subprocess, sys, tempfile, threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import request, error
import ig, write, carousel

tmp = Path(tempfile.mkdtemp())
REAL_HERE = ig.HERE
ig.DATA, ig.MEDIA = tmp, tmp / "media"  # locks and hosted media live here during tests
ig.QUEUE, ig.STATE, ig.AUTOS, ig.LOG, ig.ENV = (tmp / n for n in ("q.json", "s.json", "a.json", "t.log", ".env"))
for k in ig.SETTINGS:
    os.environ.pop(k, None)

# --- queue logic ---
q = [{"status": "pending", "at": "2026-01-01 10:00"}, {"status": "pending", "at": "2099-01-01 10:00"},
     {"status": "done", "at": "2020-01-01 00:00"}, {"status": "draft", "at": None}]
assert ig.due(q, datetime(2026, 6, 1)) == [q[0]]

# --- locks ---
with ig.file_lock("x"):
    try:
        with ig.file_lock("x", wait=0): raise AssertionError("lock should be busy")
    except SystemExit: pass
(tmp / ".y.lock").touch(); os.utime(tmp / ".y.lock", (0, 0))
with ig.file_lock("y"): pass  # stale lock from a crash is taken over
assert not (tmp / ".y.lock").exists()

# --- settings ---
ig.set_env("SUPABASE_BUCKET", "media"); ig.set_env("FB_IG_ID", "1")
assert "SUPABASE_BUCKET=media" in ig.ENV.read_text() and os.environ["SUPABASE_BUCKET"] == "media"
ig.set_env("FB_IG_ID", ""); assert "FB_IG_ID" not in ig.ENV.read_text() and "FB_IG_ID" not in os.environ
for bad in (("IG_TOKEN", "x\nCLOUDINARY_URL=evil"), ("PATH", "x")):
    try: ig.set_env(*bad); raise AssertionError("should reject")
    except SystemExit: pass
os.environ.pop("SUPABASE_BUCKET")

# --- comments / keywords / rules ---
c = [{"username": "a", "replies": {"data": [{"username": "me"}]}}, {"username": "b"}, {"username": "me"}]
assert ig.unanswered(c, "me") == [c[1]]
assert ig.keyword_hit("crm please!", "CRM") and ig.keyword_hit("send CRM", "crm")
assert not ig.keyword_hit("crms", "crm") and not ig.keyword_hit(None, "crm")
ig.validate_rules([{"keyword": "a", "dm": "b"}, {"trigger": "dm", "keyword": "a", "dm": "b", "reply": ["x"]}])
for bad in ({"keyword": "", "dm": "b"}, {"keyword": "a", "dm": "b", "trigger": "x"}, {"keyword": "a", "dm": "b", "reply": 3}):
    try: ig.validate_rules([bad]); raise AssertionError(f"should reject {bad}")
    except SystemExit: pass

# --- caption and post checks ---
ig.validate_caption("ok #a #b #c #d #e"); ig.validate_caption("C# and email@x.com #one")
for bad in ("x" * 2201, "#a #b #c #d #e #f"):
    try: ig.validate_caption(bad); raise AssertionError("should fail")
    except SystemExit: pass
for kind, media in (("reel", ["https://x/a.jpg"]), ("image", ["https://x/v.mp4"]), ("carousel", ["https://x/a.jpg"]),
                    ("image", ["https://x/a.jpg", "https://x/b.jpg"]), ("image", []), ("video", ["https://x/a.jpg"])):
    try: ig.check_post(kind, media); raise AssertionError(f"should fail {kind} {media}")
    except SystemExit: pass

# --- stubbed Instagram API ---
calls = []
NOW = datetime.now(timezone.utc)
fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S+0000")
COMMENTS = {"m1": [
    {"id": "k1", "username": "lead1", "text": "CRM please", "timestamp": fmt(NOW)},
    {"id": "k2", "username": "old", "text": "crm", "timestamp": fmt(NOW - timedelta(days=8))},
    {"id": "k3", "username": "x", "text": "nice post", "timestamp": fmt(NOW)},
    {"id": "k4", "username": "y", "text": "CRM", "timestamp": fmt(NOW), "replies": {"data": [{"username": "me"}]}}]}
CONVS = [
    {"participants": {"data": [{"username": "me", "id": "42"}, {"username": "ann", "id": "u1"}]},
     "messages": {"data": [{"id": "d1", "from": {"username": "ann", "id": "u1"}, "message": "price list?", "created_time": fmt(NOW)}]}},
    {"messages": {"data": [{"id": "d2", "from": {"username": "me", "id": "42"}, "message": "price", "created_time": fmt(NOW)}]}},
    {"messages": {"data": [{"id": "d3", "from": {"username": "bob", "id": "u2"}, "message": "PRICE", "created_time": fmt(NOW - timedelta(hours=25))}]}},
    {"messages": {"data": [{"id": "d4", "from": {"username": "cy", "id": "u3"}, "message": "hello", "created_time": fmt(NOW)}]}}]

def fake_api(method, path, _token=None, **p):
    calls.append((method, path, p))
    if path == "me": return {"user_id": "42", "username": "me", "followers_count": 10}
    if p.get("fields") == "status_code": return {"status_code": "FINISHED"}
    if path == "42/media" and method == "GET": return {"data": [{"id": "m1"}, {"id": "m2"}]}
    if path == "42/conversations": return {"data": CONVS}
    if path.endswith("/comments") and method == "GET": return {"data": COMMENTS.get(path.split("/")[0], [])}
    return {"id": f"c{len(calls)}"}

real_api = ig.api
os.environ["IG_TOKEN"] = "IGtest"  # Instagram Login path; Unified Login is tested below
ig.api = fake_api
assert ig.publish("carousel", ["https://x/a.jpg", "https://x/b.mp4"], "hi") == f"c{len(calls)}"
posts = [x for x in calls if x[0] == "POST"]
assert posts[0][2] == {"image_url": "https://x/a.jpg", "is_carousel_item": "true"}
assert posts[1][2] == {"video_url": "https://x/b.mp4", "is_carousel_item": "true", "media_type": "VIDEO"}
assert posts[2][2] == {"media_type": "CAROUSEL", "children": "c2,c3", "caption": "hi"}
assert posts[3][1] == "42/media_publish"
calls.clear(); ig.publish("reel", ["https://x/v.mp4"], "cap")
assert calls[0][2] == {"video_url": "https://x/v.mp4", "media_type": "REELS", "caption": "cap"}
calls.clear(); ig.publish("story", ["https://x/s.jpg"], "ignored")
assert calls[0][2] == {"image_url": "https://x/s.jpg", "media_type": "STORIES"}
calls.clear(); ig.send_dm("k9", "hey", comment=True)
assert calls[0][2] == {"recipient": '{"comment_id": "k9"}', "message": '{"text": "hey"}'}

# --- queue: draft -> schedule -> publish; failure recorded; cancel ---
d = ig.add_to_queue("image", ["https://x/a.jpg"], "draft")
assert d["status"] == "draft" and d["at"] is None
ig.set_time(d["id"], "2020-01-01 09:00")
later = ig.add_to_queue("image", ["https://x/a.jpg"], "", "2099-01-01 09:00")
ig.edit_queue(lambda q: q.append({"id": "bad", "at": "2020-01-01 09:00", "type": "reel", "media": ["https://x/a.jpg"], "caption": "", "status": "pending"}))
res = {r["id"]: r for r in ig.run_due()}
qq = {i["id"]: i for i in ig.load_json(ig.QUEUE, [])}
assert qq[d["id"]]["status"] == "done" and qq[d["id"]]["media_id"] and qq[later["id"]]["status"] == "pending"
assert qq["bad"]["status"] == "failed" and "reel" in qq["bad"]["error"] and len(res) == 2
assert ig.run_due() == []  # nothing republished
ig.set_time("bad", "2099-01-01 10:00")  # retry a failed post
assert ig.cancel(later["id"]) == {"removed": 1}
# an unexpected error (e.g. a network timeout) marks the post failed instead of leaving it "publishing"
real_publish, ig.publish = ig.publish, lambda *a: (_ for _ in ()).throw(TimeoutError())
ig.set_time("bad", "2020-01-01 10:00")
assert ig.run_due()[0]["status"] == "failed" and {i["id"]: i for i in ig.load_json(ig.QUEUE, [])}["bad"]["error"] == "TimeoutError"
ig.publish = real_publish
for bad in (lambda: ig.set_time(d["id"], "2030-01-01 10:00"), lambda: ig.add_to_queue("image", ["https://x/a.jpg"], "", "tomorrow"),
            lambda: ig.set_time("bad", "2026-12-20T18:00+05:00")):
    try: bad(); raise AssertionError("should fail")
    except SystemExit: pass

# --- automations: comment-to-DM and DM keyword, each at most once ---
for bad in ({"keyword": "A", "dm": "Hey {{first_name}}"}, {"keyword": "A", "dm": "ok", "reply": ["Hi {name}"]}):
    try: ig.validate_rules([bad]); raise AssertionError("unknown placeholder must be refused")
    except SystemExit as e: assert "{username}" in str(e)
for bad, why in (({"keyword": ".", "dm": "x", "trigger": "dm"}, "letter or number"), ({"keyword": "A", "dm": "x", "media_id": "All recent posts"}, "post ID")):
    try: ig.validate_rules([bad]); raise AssertionError(f"must refuse {bad}")
    except SystemExit as e: assert why in str(e), e
ig.save_rules([{"keyword": "CRM", "dm": "Hey {username}, here you go", "reply": ["Sent, {username}!"]}, {"trigger": "dm", "keyword": "price", "dm": "Prices: ..."}])
calls.clear(); out = ig.run_automations()
assert [(o["trigger"], o.get("comment_id") or o.get("message_id")) for o in out] == [("comment", "k1"), ("dm", "d1")], out
assert all(o["dm"] == "sent" for o in out) and out[0]["reply"] == "sent"
assert ("POST", "42/messages", {"recipient": '{"comment_id": "k1"}', "message": '{"text": "Hey lead1, here you go"}'}) in calls
assert ("POST", "k1/replies", {"message": "Sent, lead1!"}) in calls
assert ("POST", "42/messages", {"recipient": '{"id": "u1"}', "message": '{"text": "Prices: ..."}'}) in calls
assert ig.run_automations() == []  # second run: already handled, never double-DMs
st = ig.load_json(ig.STATE, {}); assert st["sent_to"] == ["crm|lead1", "price|" + out[1]["username"].lower()]
ig.save_json(ig.STATE, {**st, "handled": [], "handled_dm": []})  # same people trigger the keyword again
calls.clear(); again = ig.run_automations()
assert [o.get("skipped") for o in again] == ["already sent to them"] * 2 and not [c for c in calls if c[0] == "POST"], again
real_send = ig.send_dm
def failing_send(*a, **k): raise SystemExit("Instagram said no")
ig.send_dm = failing_send; ig.save_json(ig.STATE, {})
assert all(o.get("error") for o in ig.run_automations()) and ig.load_json(ig.STATE, {})["sent_to"] == []  # failed: not marked
ig.send_dm = real_send
ig.save_rules([{"keyword": "CRM", "dm": "x", "media_id": "999"}]); ig.STATE.unlink()
assert ig.run_automations() == []  # rule limited to another post
ig.LOG.unlink(missing_ok=True)
t = ig.tick(); assert "published" in t and "automations" in t and not ig.LOG.exists()  # idle run: not logged
ig.add_to_queue("image", ["https://x/a.jpg"], "", "2020-01-01 09:00")
t = ig.tick(); assert t["published"][0]["status"] == "done" and ig.LOG.exists()  # eventful run: logged
with ig.file_lock("tick"):
    assert ig.tick() == {"skipped": "another run is in progress"}

# --- Telegram: one alert per waiting comment/DM (once), swipe-replies sent to Instagram, strangers ignored ---
sent, updates = [], []
def fake_tg(method, **p):
    if method == "getUpdates":
        if "offset" not in p: return paired + [{"message": {"text": "/start", "chat": {"id": 666, "type": "private", "first_name": "Stranger"}}}]
        return [u for u in updates if u["update_id"] >= p["offset"]]
    if p.get("chat_id") == "fail": raise SystemExit("Telegram: down")
    sent.append(p); return {"message_id": 100 + len(sent)}
real_tg, ig.telegram = ig.telegram, fake_tg
assert ig.alert_new() == [] and ig.telegram_replies() == []  # not configured: silent
os.environ["TELEGRAM_BOT_TOKEN"] = "1:x"
paired = []
try: ig.connect_telegram(); raise AssertionError("a stranger must not get linked")
except SystemExit as e: assert ig.telegram_code() in str(e) and "TELEGRAM_CHAT_ID" not in os.environ
paired = [{"message": {"text": ig.telegram_code(), "chat": {"id": 7, "type": "private", "first_name": "Owner"}}}]
assert ig.connect_telegram() == {"connected": True, "name": "Owner"} and os.environ["TELEGRAM_CHAT_ID"] == "7" and sent
ig.save_json(ig.STATE, {"handled": ["k1"], "handled_dm": ["d1"]}); sent.clear()
os.environ["TELEGRAM_CHAT_ID"] = "fail"
try: ig.alert_new(); raise AssertionError("send failure should surface")
except SystemExit: pass
assert ig.load_json(ig.STATE, {}).get("alerted", []) == []  # nothing marked: retried next time
st = ig.load_json(ig.STATE, {}); st["alert_checked"] = 0; ig.save_json(ig.STATE, st)
os.environ["TELEGRAM_CHAT_ID"] = "7"
got = ig.alert_new()
assert sorted(got) == sorted(["k2", "k3", "d4"]), got  # k1/d1 automated, k4 answered, d2 mine, d3 too old
assert len(sent) == 3 and "@cy:\nhello" in sent[2]["text"] and '"dm:"' in sent[0]["text"]
import re; msg = {re.search(r"@([\w.]+)", s["text"])[1]: 101 + i for i, s in enumerate(sent)}  # username -> alert message id
assert ig.alert_new() == []  # throttled
st = ig.load_json(ig.STATE, {}); st["alert_checked"] = 0; ig.save_json(ig.STATE, st)
assert ig.alert_new() == [] and len(sent) == 3  # nothing new: no repeats
def upd(n, text, reply_to=None, chat=7):
    m = {"message_id": 500 + n, "chat": {"id": chat}, "text": text}
    if reply_to: m["reply_to_message"] = {"message_id": reply_to}
    return {"update_id": n, "message": m}
updates[:] = [upd(1, "Thanks, glad it helped", msg["x"]), upd(2, "dm: sent you the guide", msg["old"]), upd(3, "Hi Cy, yes we can", msg["cy"]),
              upd(4, "hello?"), upd(8, "old alert", 42), upd(5, "/start"), upd(6, "send this", msg["x"], chat=999), upd(7, "dm:", msg["x"])]
calls.clear(); sent.clear()
out = ig.telegram_replies()
assert ("POST", "k3/replies", {"message": "Thanks, glad it helped"}) in calls
assert ("POST", "42/messages", {"recipient": '{"comment_id": "k2"}', "message": '{"text": "sent you the guide"}'}) in calls
assert ("POST", "42/messages", {"recipient": '{"id": "u3"}', "message": '{"text": "Hi Cy, yes we can"}'}) in calls
assert len([c for c in calls if c[0] == "POST"]) == 3  # the stranger's message and the empty "dm:" sent nothing
assert [o.get("error") is None for o in out] == [True, True, True, False] and out[1]["as"] == "dm"
notes = [s["text"] for s in sent]
assert notes[0] == "Sent to @x as a public reply." and "swipe left" in notes[3] and "can't tell who" in notes[4] and notes[5].startswith("Not sent: the reply is empty")
assert all(s["chat_id"] == "7" for s in sent)  # never answers anyone else
calls.clear(); assert ig.telegram_replies() == [] and not calls  # offset advanced: nothing sent twice
ig.telegram = real_tg; os.environ.pop("TELEGRAM_BOT_TOKEN"); os.environ.pop("TELEGRAM_CHAT_ID")
try: ig.telegram("getMe"); raise AssertionError("needs token")
except SystemExit as e: assert "token" in str(e)

# --- media hosting ---
from PIL import Image
png = tmp / "pic.png"; Image.new("RGBA", (40, 50), (0, 153, 131, 255)).save(png)
sent = {}
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
def fake_urlopen(req, timeout):
    sent.update(url=req.full_url, body=req.data, headers=dict(req.header_items()), method=req.get_method())
    return Resp(json.dumps({"secure_url": "https://res.cloudinary.com/c/image/upload/v1/instagram/abc.jpg", "resource_type": "image"}).encode())
real_urlopen = ig.request.urlopen
ig.request.urlopen = fake_urlopen
try: ig.upload(str(png)); raise AssertionError("no host configured should fail")
except SystemExit: pass
os.environ["CLOUDINARY_URL"] = "CLOUDINARY_URL=cloudinary://123:SECRET@mycloud"  # pasted with the prefix still works
assert ig.upload(str(png)) == "https://res.cloudinary.com/c/image/upload/v1/instagram/abc.jpg"
assert sent["url"] == "https://api.cloudinary.com/v1_1/mycloud/auto/upload" and b"\xff\xd8" in sent["body"]  # PNG sent as JPEG
ts = sent["body"].split(b'name="timestamp"\r\n\r\n')[1].split(b"\r\n")[0].decode()
assert hashlib.sha1(f"folder=instagram&timestamp={ts}SECRET".encode()).hexdigest().encode() in sent["body"]
os.environ.update(SUPABASE_URL="https://abc.supabase.co/", SUPABASE_KEY="sb_secret_xyz")
u = ig.upload(str(png))
assert u.startswith("https://abc.supabase.co/storage/v1/object/public/instagram/") and u.endswith(".jpg")
assert sent["url"].startswith("https://abc.supabase.co/storage/v1/object/instagram/") and sent["method"] == "POST"
assert sent["headers"]["Apikey"] == "sb_secret_xyz" and "Authorization" not in sent["headers"] and sent["headers"]["Content-type"] == "image/jpeg"
os.environ["SUPABASE_KEY"] = "eyJhbGciOi.legacy"; ig.upload(str(png))
assert sent["headers"]["Authorization"] == "Bearer eyJhbGciOi.legacy"
for k in ("CLOUDINARY_URL", "SUPABASE_URL", "SUPABASE_KEY"): os.environ.pop(k)
assert ig.resolve_media(["https://a/b.jpg"]) == ["https://a/b.jpg"]
ig.request.urlopen = real_urlopen

# --- text tools ---
text, rep = write.clean("Hi​ there — friend.\nFamily 👨‍👩‍👧 ok‍.\n— item\n10–20 leads")
assert text == "Hi there, friend.\nFamily 👨‍👩‍👧 ok.\n- item\n10-20 leads", repr(text)
assert rep == {"invisible_removed": 2, "dashes_replaced": 3}
chk = write.check("Stop losing leads after 6pm.\nHere's why\nthird line #crm #ai")
assert chk["visible_before_more"] == "Stop losing leads after 6pm.\nHere's why" and chk["issues"] == []
assert any("hashtag" in i for i in write.check("#a " * 6)["issues"])
assert {f["phrase"] for f in write.flags("Let's dive in and unlock growth")} == {"let's dive in", "unlock"}
good, weak = write.score_hook("Stop losing 40% of your leads after 6pm"), write.score_hook("Hey guys, in this video some tips and stuff")
assert good["score"] > 70 > weak["score"], (good, weak)

# --- carousel render ---
r = carousel.render({"handle": "@x", "slides": [{"title": "Cover", "body": "b"}, {"title": "Two", "body": "- a\n- b →"}, {"title": "End"}]}, tmp / "car")
assert len(r["slides"]) == 3 and all(Image.open(p).size == (1080, 1350) and Image.open(p).format == "JPEG" for p in r["slides"])
assert r["warnings"] == []

# --- dashboard server over real HTTP ---
import server
from http.server import ThreadingHTTPServer
server.PORT, server.OUT, server.WEB, server.UPLOADS = 8799, tmp / "out", REAL_HERE / "web", tmp / "up"
srv = ThreadingHTTPServer(("127.0.0.1", 8799), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
def http(path, body=None, method=None, headers=None, raw=None):
    h = {"X-Requested-With": "ig-dashboard", **(headers or {})}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None: h["Content-Type"] = "application/json"
    try:
        with request.urlopen(request.Request(f"http://127.0.0.1:8799{path}", data=data, headers=h, method=method or ("POST" if data is not None else "GET"))) as resp:
            return resp.status, resp.read()
    except error.HTTPError as e:
        return e.code, e.read()
st, page = http("/"); assert st == 200 and b"RevGrit" in page
assert http("/api/queue", headers={"X-Requested-With": "evil"})[0] == 403   # other websites can't call the API
assert http("/api/queue", headers={"Host": "evil.com:8799"})[0] == 403      # DNS rebinding blocked
assert http("/out/../q.json")[0] == 404 and http("/out/..%2Fq.json")[0] == 404
st, font = http("/fonts/Inter-600.ttf"); assert st == 200 and len(font) > 10000  # brand font for the dashboard
assert http("/fonts/../ig.py")[0] == 404 and http("/fonts/Inter-500.ttf")[0] == 404
os.environ.pop("IG_TOKEN"); ig.reset_me()
st, body = http("/api/status"); s = json.loads(body); assert st == 200 and s["connected"] is False and "queue" in s
os.environ["IG_TOKEN"] = "IGt"; ig.reset_me()
s = json.loads(http("/api/status")[1]); assert s["connected"] and s["profile"]["username"] == "me"
st, body = http("/api/queue", {"type": "image", "media": ["https://x/a.jpg"], "caption": "hi", "when": "2099-01-01T09:00"})
item = json.loads(body); assert st == 200 and item["status"] == "pending" and item["at"] == "2099-01-01T09:00"
st, body = http("/api/queue", {"type": "reel", "media": ["https://x/a.jpg"], "when": "now"}); assert st == 400 and b"reel" in body
st, body = http("/api/queue", {"type": "image", "media": ["https://x/a.jpg"], "when": "draft"}); assert json.loads(body)["status"] == "draft"
assert http(f"/api/queue/{item['id']}/cancel", {})[1] == b'{"removed": 1}'
assert http("/api/automations", {"rules": [{"keyword": "", "dm": "x"}]})[0] == 400
assert http("/api/automations", {"rules": [{"keyword": "GUIDE", "dm": "here"}]})[0] == 200
assert json.loads(http("/api/check", {"caption": "#a #b #c #d #e #f"})[1])["issues"]
st, body = http("/api/slides", {"handle": "@me", "slides": [{"title": "A"}, {"title": "B"}]}); sl = json.loads(body)
assert st == 200 and len(sl["files"]) == 2 and http(sl["previews"][0])[0] == 200
assert http("/api/upload?name=x.exe", raw=b"MZ")[0] == 400
st, body = http("/api/comments/k1/reply", {"text": "thanks"}); assert st == 200
assert http("/api/comments/k1/reply", {"text": " "})[0] == 400
assert json.loads(http("/api/dms")[1])["me"] == "me"
st, body = http("/api/settings", {"PATH": "x"}); assert st == 400
assert http("/api/nope")[0] == 404
ig.LOG.write_text("".join(json.dumps({"at": f"2026-01-01T00:00:{i:02d}"}) + "\n" for i in range(61)), encoding="utf-8")
assert len(json.loads(http("/api/log")[1])) == 60 and len(json.loads(http("/api/log?all=1")[1])) == 61  # full history on request
assert http("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "ping"})[0] == 401  # no password set: remote MCP stays off

# --- server mode (Railway): password login, self-hosted media, remote MCP ---
server.PASSWORD, server.PUBLIC_URL = "s3cret-pass", "https://dash.example"
os.environ["PUBLIC_URL"] = "https://dash.example"
assert http("/api/queue")[0] == 401 and http("/")[0] == 200                     # page loads, data needs login
assert http("/api/queue", headers={"Host": "dash.example"})[0] == 401            # public domain allowed, still locked
for length, want in (("999999", 413), ("-1", 400)):  # no login yet: huge or invalid bodies are refused, not read
    c = http_client.HTTPConnection("127.0.0.1", 8799, timeout=10); c.putrequest("POST", "/api/login")
    c.putheader("X-Requested-With", "ig-dashboard"); c.putheader("Content-Length", length); c.endheaders()
    assert c.getresponse().status == want; c.close()
server.ADMIN_ID = "boss"
assert http("/api/login", {"user": "boss", "password": "wrong"})[0] == 401
assert http("/api/login", {"user": "intruder", "password": "s3cret-pass"})[0] == 401  # right password, wrong admin ID
with request.urlopen(request.Request("http://127.0.0.1:8799/api/login", data=b'{"user": "Boss", "password": "s3cret-pass"}',
                                     headers={"X-Requested-With": "ig-dashboard", "Content-Type": "application/json"})) as resp:
    set_cookie = resp.headers["Set-Cookie"]
assert "HttpOnly" in set_cookie and "SameSite=Strict" in set_cookie and "Secure" in set_cookie
ck = {"Cookie": set_cookie.split(";")[0]}
assert http("/api/queue", headers=ck)[0] == 200
assert http("/api/queue", headers={"Cookie": "igs=" + "0" * 64})[0] == 401
assert http(sl["previews"][0])[0] == 404 and http(sl["previews"][0], headers=ck)[0] == 200  # slide previews need login too
buf = io.BytesIO(); Image.new("RGB", (40, 30), "red").save(buf, "PNG")
st, body = http("/api/upload?name=a.png", raw=buf.getvalue(), headers=ck); up = json.loads(body)
assert st == 200 and up["url"].startswith("https://dash.example/media/") and up["url"].endswith(".jpg"), body
mpath = "/media/" + up["url"].rsplit("/", 1)[1]
def raw_get(path, headers=None, method="GET"):  # what Instagram does: no cookie, no custom header
    try:
        with request.urlopen(request.Request(f"http://127.0.0.1:8799{path}", headers=headers or {}, method=method)) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
st, hd, data = raw_get(mpath); assert st == 200 and hd["Content-Type"] == "image/jpeg" and data[:2] == b"\xff\xd8"
st, hd, part = raw_get(mpath, {"Range": "bytes=0-9"}); assert st == 206 and part == data[:10] and hd["Content-Range"] == f"bytes 0-9/{len(data)}"
st, hd, part = raw_get(mpath, {"Range": "bytes=-4"}); assert st == 206 and part == data[-4:]
assert raw_get(mpath, {"Range": f"bytes={len(data)}-"})[0] == 416
st, hd, part = raw_get(mpath, method="HEAD"); assert st == 200 and part == b"" and int(hd["Content-Length"]) == len(data)
assert raw_get("/media/../q.json")[0] == 404 and raw_get("/media/" + "a" * 32 + ".jpg")[0] == 404 and raw_get("/media/x.jpg")[0] == 404
token = server.session_token()
mcp = lambda m, auth="Bearer " + token: raw_post("/mcp", m, auth)
def raw_post(path, msg, auth):
    try:
        with request.urlopen(request.Request(f"http://127.0.0.1:8799{path}", data=json.dumps(msg).encode(),
                                             headers={"Authorization": auth, "Content-Type": "application/json"})) as resp:
            return resp.status, resp.read()
    except error.HTTPError as e:
        return e.code, e.read()
assert mcp({"jsonrpc": "2.0", "id": 1, "method": "ping"}, "Bearer wrong")[0] == 401
st, body = mcp({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}); assert st == 200 and len(json.loads(body)["result"]["tools"]) >= 20
assert mcp({"jsonrpc": "2.0", "method": "notifications/initialized"})[0] == 202
assert raw_get("/mcp")[0] == 405
assert token in json.loads(http("/api/mcp-config", headers=ck)[1])["command"]
assert json.loads(http("/api/status", headers=ck)[1])["server"] is True
server.PASSWORD, server.PUBLIC_URL = "", ""
srv.shutdown()

# --- media cleanup: old files go, files a waiting post still needs stay ---
(ig.MEDIA / "old.jpg").write_bytes(b"x"); (ig.MEDIA / "kept.jpg").write_bytes(b"x")
for n in ("old.jpg", "kept.jpg"): os.utime(ig.MEDIA / n, (0, 0))
ig.save_json(ig.QUEUE, [{"status": "pending", "media": ["https://dash.example/media/kept.jpg"]}])
assert ig.prune_media() == 1 and not (ig.MEDIA / "old.jpg").exists() and (ig.MEDIA / "kept.jpg").exists() and (ig.MEDIA / mpath[7:]).exists()
ig.save_json(ig.QUEUE, [])
os.environ.pop("PUBLIC_URL")

# --- a public server without a password refuses to start ---
server.HOST = "0.0.0.0"
try: server.serve(); raise AssertionError("must refuse without DASHBOARD_PASSWORD")
except SystemExit as e: assert "DASHBOARD_PASSWORD" in str(e)
server.HOST = "127.0.0.1"

# --- Unified Login (apps created since 2026): graph.facebook.com + assigned_instagram_accounts ---
seen = []
def cap(req, timeout):
    seen.append(req.full_url); return Resp(b'{"data": []}')
ig.request.urlopen = cap
os.environ["IG_TOKEN"] = "EAAunified"; real_api("GET", "me/assigned_instagram_accounts")
ig.request.urlopen = lambda req, timeout: Resp(b'{"paging": {"next": "https://graph.facebook.com/x?access_token=EAAunified&after=1"}}')
assert "EAAunified" not in json.dumps(real_api("GET", "x/conversations"))  # tokens in paging links are scrubbed
ig.request.urlopen = cap
for bad in ("http://evil.example/x", "https://graph.facebook.com.evil.example/x", "https://graph.facebook.com@evil.example/x", "http://graph.facebook.com/x"):
    n = len(seen)
    try: real_api("POST", bad); raise AssertionError("token sent to " + bad)
    except SystemExit as e: assert "blocked" in str(e) and len(seen) == n
assert seen[-1].startswith("https://graph.facebook.com/v27.0/me/assigned_instagram_accounts?"), seen[-1]
os.environ["IG_TOKEN"] = "IGAAold"; real_api("GET", "me")
assert seen[-1].startswith("https://graph.instagram.com/v27.0/me?"), seen[-1]
ig.request.urlopen = real_urlopen
os.environ["IG_TOKEN"] = "EAAunified"; ig.reset_me(); ucalls = []
def unified_api(method, path, _token=None, **p):
    ucalls.append((method, path, p))
    if path == "me/assigned_instagram_accounts": return {"data": [{"id": "1784"}, {"id": "1785"}]}
    if path in ("1784", "1785"): return {"username": "revgritpro" if path == "1784" else "other", "followers_count": 5}
    if p.get("fields") == "status_code": return {"status_code": "FINISHED"}
    return {"id": "c1"}
ig.api = unified_api
assert ig.me() == {"username": "revgritpro", "followers_count": 5, "user_id": "1784"}
ig.publish("image", ["https://x/a.jpg"], "hi")
assert ("POST", "1784/media", {"image_url": "https://x/a.jpg", "caption": "hi"}) in ucalls and ("POST", "1784/media_publish", {"creation_id": "c1"}) in ucalls
os.environ["IG_ACCOUNT_ID"] = "1785"; ig.reset_me(); assert ig.me()["user_id"] == "1785"; os.environ.pop("IG_ACCOUNT_ID")
ig.reset_me(); ig.api = lambda *a, **k: {"data": []}
try: ig.me(); raise AssertionError("no shared account should fail clearly")
except SystemExit as e: assert "no Instagram account" in str(e)
assert ig.refresh_token()["refreshed"] is False
os.environ.pop("IG_TOKEN"); ig.reset_me()

# --- reels also report skip rate and watch time; other posts are never asked for them ---
asked = []
def insights_api(method, path, **params):
    asked.append(params["metric"])
    if "," in params["metric"]: raise SystemExit("unsupported metric")
    return {"data": [{"name": params["metric"], "values": [{"value": 7}]}]}
ig.api = insights_api
assert ig.media_insights("1", reel=True)["reels_skip_rate"] == 7
asked.clear(); assert "reels_skip_rate" not in ig.media_insights("1") and not any("reels" in m for m in asked)

# --- MCP server over its real stdio protocol (fresh process, no token) ---
env = {k: v for k, v in os.environ.items() if k not in ig.SETTINGS}
msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "score_hooks", "arguments": {"hooks": ["Stop losing leads after 6pm"]}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "set_post_time", "arguments": {"id": "nope", "at": "tomorrow"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 6, "method": "ping"}]
p = subprocess.run([sys.executable, str(REAL_HERE / "mcp_server.py")], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                   capture_output=True, text=True, encoding="utf-8", env={**env, "IG_TOKEN": ""}, timeout=60)
replies = {r["id"]: r for r in map(json.loads, p.stdout.splitlines())}
assert sorted(replies) == [1, 2, 3, 4, 5, 6], p.stdout + p.stderr  # notification got no reply
assert replies[1]["result"]["protocolVersion"] == "2025-06-18" and "tools" in replies[1]["result"]["capabilities"]
names = {t["name"] for t in replies[2]["result"]["tools"]}
assert {"publish_now", "schedule_post", "reply_to_comment", "send_dm", "save_automations", "render_slides", "get_account_stats"} <= names
assert all(t["inputSchema"]["type"] == "object" for t in replies[2]["result"]["tools"])
assert replies[3]["result"]["isError"] is False and json.loads(replies[3]["result"]["content"][0]["text"])[0]["score"] > 0
assert replies[4]["result"]["isError"] is True and "bad time" in replies[4]["result"]["content"][0]["text"]  # no token or network needed
assert replies[5]["error"]["code"] == -32602 and replies[6]["result"] == {}
print("all checks passed")
