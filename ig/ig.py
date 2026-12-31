#!/usr/bin/env python3
"""Instagram engine + CLI. Shared by the dashboard (server.py), the MCP server (mcp_server.py) and the ig-* skills.
Talks to Instagram's official Graph API directly: no third-party service, no subscription. Stdlib (+ Pillow to
convert images to JPEG). Every CLI command prints JSON. Setup: README.md"""
import argparse, hashlib, json, os, random, re, shutil, sys, tempfile, time, uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import request, parse, error

HERE = Path(__file__).parent
DATA = Path(os.environ.get("IG_DATA") or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or HERE)  # on a server: a persistent volume, so data survives redeploys
MEDIA = DATA / "media"
ENV, QUEUE, STATE, AUTOS, LOG = (DATA / n for n in (".env", "queue.json", "state.json", "automations.json", "tick.log"))
VER = "v27.0"  # Graph API version (Meta's Unified Login docs use v27.0); bump when Meta retires it
IG = f"https://graph.instagram.com/{VER}"
FB = f"https://graph.facebook.com/{VER}"
VIDEO_EXT = (".mp4", ".mov")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
TYPES = ("image", "reel", "carousel", "story")
SETTINGS = ("IG_TOKEN", "CLOUDINARY_URL", "SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_BUCKET", "FB_TOKEN", "FB_IG_ID",
            "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
MEDIA_METRICS = ("reach", "views", "saved", "shares", "total_interactions", "likes", "comments")
REEL_METRICS = ("reels_skip_rate", "ig_reels_avg_watch_time")  # skipped in the first 3 s; average watch time in ms
ACCOUNT_METRICS = ("reach", "views", "accounts_engaged", "total_interactions", "likes", "comments",
                   "shares", "saves", "profile_links_taps", "follows_and_unfollows")


# ---------- config ----------
def load_env():
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and not k.strip().startswith("#"):
                os.environ[k.strip()] = v.strip()


def set_env(key, value):
    """Write one setting to ig/.env (atomic) and to this process."""
    value = (value or "").strip()
    if key not in SETTINGS or "\n" in value or "\r" in value:
        raise SystemExit(f"invalid setting {key}")
    lines = [l for l in ENV.read_text(encoding="utf-8").splitlines() if not l.startswith(key + "=")] if ENV.exists() else []
    if value:
        lines.append(f"{key}={value}")
        os.environ[key] = value
    else:
        os.environ.pop(key, None)
    tmp = ENV.with_suffix(".envtmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(ENV)
    reset_me()


def api(method, path, _token=None, **params):
    tok = _token or os.environ.get("IG_TOKEN")
    if not tok:
        raise SystemExit("Instagram isn't connected: add IG_TOKEN in Settings or ig/.env (see README.md)")
    params["access_token"] = tok
    url = path if path.startswith("http") else f"{IG if not unified() else FB}/{path}"
    if not url.startswith(("https://graph.instagram.com/", "https://graph.facebook.com/")):
        raise SystemExit("blocked: the Instagram token is only ever sent to Instagram")  # an id can come from Claude reading strangers' messages
    data = None
    if method == "GET":
        url += "?" + parse.urlencode(params)
    else:
        data = parse.urlencode(params).encode()
    try:
        with request.urlopen(request.Request(url, data=data, method=method), timeout=60) as r:
            # paging links embed the access token: scrub it so it never reaches the dashboard, logs or Claude
            return json.loads(r.read().decode().replace(tok, "<hidden>"))
    except error.HTTPError as e:
        raise SystemExit(f"Instagram API error {e.code}: {e.read().decode(errors='replace').replace(tok, '<hidden>')}")
    except error.URLError as e:
        raise SystemExit(f"Network error: {e.reason}")


# ---------- files and locks (CLI, dashboard, scheduler and MCP server may run at the same time) ----------
def save_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)  # atomic, so a crash never truncates the file


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


@contextmanager
def file_lock(name, stale=60, wait=15):
    """Cross-process lock via an exclusive lock file. A lock older than `stale` seconds is from a crashed run."""
    path = DATA / f".{name}.lock"
    end = time.time() + wait
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > stale:
                    path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.time() >= end:
                raise SystemExit(f"{name} is busy, try again in a moment")
            time.sleep(0.1)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def edit_queue(fn):
    """Load, change and save the queue under the lock so no writer overwrites another."""
    with file_lock("queue"):
        q = load_json(QUEUE, [])
        out = fn(q)
        save_json(QUEUE, q)
        return out


_me = None
def unified():
    """Two Meta setups: Instagram Login tokens start with "IG" and use graph.instagram.com.
    Unified Login (the only option for apps created since 2026) uses graph.facebook.com."""
    return not os.environ.get("IG_TOKEN", "").startswith("IG")


def me():
    """Profile of the connected account; user_id is the Instagram account ID every endpoint uses."""
    global _me
    if _me:
        return _me
    if not unified():
        _me = api("GET", "me", fields="user_id,username,name,biography,website,account_type,profile_picture_url,"
                                      "followers_count,follows_count,media_count")
        return _me
    accts = api("GET", "me/assigned_instagram_accounts")["data"]  # Unified Login: /me is not the Instagram account
    if not accts:
        raise SystemExit("the token works but no Instagram account is shared with it: generate it again and pick @revgritpro")
    want = os.environ.get("IG_ACCOUNT_ID")
    igid = next((a["id"] for a in accts if a["id"] == want), accts[0]["id"])
    prof = api("GET", igid, fields="username,name,biography,website,profile_picture_url,followers_count,follows_count,media_count")
    _me = {**prof, "user_id": igid}
    return _me


def reset_me():
    global _me
    _me = None


# ---------- media hosting: Instagram only downloads from public URLs ----------
def as_jpeg(p):
    """Instagram accepts only JPEG images: convert PNG/WebP locally."""
    if p.suffix.lower() in (".jpg", ".jpeg") or p.suffix.lower() in VIDEO_EXT:
        return p
    from PIL import Image
    out = Path(tempfile.gettempdir()) / f"ig-{uuid.uuid4().hex}.jpg"
    with Image.open(p) as im:
        im.convert("RGB").save(out, "JPEG", quality=92)
    return out


def upload(path):
    """Local file -> public HTTPS URL: Supabase Storage or Cloudinary if set, else this server itself (PUBLIC_URL)."""
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"file not found: {path}")
    if p.suffix.lower() not in IMAGE_EXT + VIDEO_EXT:
        raise SystemExit(f"unsupported file type {p.suffix}: use JPG, PNG, WebP, MP4 or MOV")
    src = as_jpeg(p)
    try:
        if os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_KEY"):
            return upload_supabase(src)
        if os.environ.get("CLOUDINARY_URL"):
            return upload_cloudinary(src)
        if os.environ.get("PUBLIC_URL"):
            MEDIA.mkdir(parents=True, exist_ok=True)
            name = f"{uuid.uuid4().hex}{src.suffix.lower()}"  # unguessable: the link itself is the access control
            shutil.copyfile(src, MEDIA / name)
            return f"{os.environ['PUBLIC_URL'].rstrip('/')}/media/{name}"
        raise SystemExit("no media host set: add Supabase or Cloudinary keys in Settings (README.md)")
    finally:
        if src != p:
            src.unlink(missing_ok=True)


def upload_supabase(p):
    base, key = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_KEY"]
    bucket = os.environ.get("SUPABASE_BUCKET") or "instagram"
    name = f"{uuid.uuid4().hex}{p.suffix.lower()}"
    ctype = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4", ".mov": "video/quicktime"}[p.suffix.lower()]
    headers = {"apikey": key, "Content-Type": ctype}
    if key.startswith("eyJ"):  # legacy JWT service_role key also goes in Authorization; new sb_secret_ keys don't
        headers["Authorization"] = f"Bearer {key}"
    req = request.Request(f"{base}/storage/v1/object/{bucket}/{name}", data=p.read_bytes(), headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=600):
            pass
    except error.HTTPError as e:
        raise SystemExit(f"Supabase upload failed {e.code}: {e.read().decode(errors='replace')}")
    return f"{base}/storage/v1/object/public/{bucket}/{name}"


def upload_cloudinary(p):
    m = re.fullmatch(r"cloudinary://([^:]+):([^@]+)@(.+)", os.environ.get("CLOUDINARY_URL", "").removeprefix("CLOUDINARY_URL="))
    if not m:
        raise SystemExit("CLOUDINARY_URL is invalid: copy the 'API environment variable' from your Cloudinary dashboard")
    key, secret, cloud = m.groups()
    ts = str(int(time.time()))
    fields = {"api_key": key, "timestamp": ts, "folder": "instagram",
              "signature": hashlib.sha1(f"folder=instagram&timestamp={ts}{secret}".encode()).hexdigest()}
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="file{p.suffix.lower()}"\r\n'
             f"Content-Type: application/octet-stream\r\n\r\n").encode() + p.read_bytes() + f"\r\n--{b}--\r\n".encode()
    req = request.Request(f"https://api.cloudinary.com/v1_1/{cloud}/auto/upload", data=body,
                          headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with request.urlopen(req, timeout=600) as r:
            res = json.load(r)
    except error.HTTPError as e:
        raise SystemExit(f"Cloudinary upload failed {e.code}: {e.read().decode(errors='replace')}")
    url = res["secure_url"]
    return url if res.get("resource_type") == "video" else url.rsplit(".", 1)[0] + ".jpg"


def resolve_media(items):
    return [x if x.startswith(("https://", "http://")) else upload(x) for x in items]


def validate_caption(c):
    if len(c) > 2200:
        raise SystemExit(f"caption is {len(c)} characters; Instagram allows 2200")
    if len(re.findall(r"(?<!\w)#\w+", c)) > 5:
        raise SystemExit("caption has more than 5 hashtags; Instagram allows 5")


def check_time(at):
    try:
        t = datetime.fromisoformat(at)
    except (ValueError, TypeError):
        raise SystemExit(f'bad time "{at}": use local time like "2026-12-10 18:00"')
    if t.tzinfo:  # the scheduler compares against the server's naive clock; an offset would crash every run
        raise SystemExit(f'bad time "{at}": leave out the timezone, use server time like "2026-12-10 18:00"')


# ---------- publishing ----------
def is_video(url):
    return url.lower().split("?")[0].endswith(VIDEO_EXT)


def container(uid, url, **extra):
    return api("POST", f"{uid}/media", **{("video_url" if is_video(url) else "image_url"): url}, **extra)["id"]


def wait(cid):
    for _ in range(120):  # video processing can take several minutes
        s = api("GET", cid, fields="status_code")["status_code"]
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram could not process media container {cid}: {s}")
        time.sleep(5)
    raise SystemExit(f"media container {cid} still processing after 10 min")


def check_post(kind, media):
    if kind not in TYPES:
        raise SystemExit(f"type must be one of {', '.join(TYPES)}")
    if not media:
        raise SystemExit("add at least one photo or video")
    if kind == "carousel" and not 2 <= len(media) <= 20:
        raise SystemExit("a carousel needs 2-20 photos or videos")
    if kind != "carousel" and len(media) != 1:
        raise SystemExit(f"a {kind} takes exactly one file (use carousel for several)")
    if kind == "reel" and not is_video(media[0]):
        raise SystemExit("a reel needs an .mp4 or .mov video")
    if kind == "image" and is_video(media[0]):
        raise SystemExit("videos post as a reel")


def publish(kind, media, caption=""):
    check_post(kind, media)
    uid = me()["user_id"]
    if kind == "carousel":
        kids = [container(uid, m, is_carousel_item="true", **({"media_type": "VIDEO"} if is_video(m) else {}))
                for m in media]
        for k in kids:
            wait(k)
        cid = api("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    elif kind == "reel":
        cid = container(uid, media[0], media_type="REELS", caption=caption)
    elif kind == "story":
        cid = container(uid, media[0], media_type="STORIES")  # API stories take no caption or stickers
    else:
        cid = container(uid, media[0], caption=caption)
    wait(cid)
    return api("POST", f"{uid}/media_publish", creation_id=cid)["id"]


# ---------- queue ----------
def add_to_queue(kind, media, caption="", at=None):
    """at=None saves a draft. Media is checked and uploaded now, so problems show up before the post is due."""
    if at:
        check_time(at)
    validate_caption(caption)
    check_post(kind, media)
    item = {"id": uuid.uuid4().hex[:8], "at": at, "type": kind, "media": resolve_media(media),
            "caption": caption, "status": "pending" if at else "draft", "created": datetime.now().isoformat(timespec="seconds")}
    edit_queue(lambda q: q.append(item))
    return item


def set_time(qid, at):
    check_time(at)
    def change(q):
        item = next((i for i in q if i["id"] == qid), None)
        if not item or item["status"] not in ("draft", "pending", "failed"):
            raise SystemExit(f"no draft, pending or failed post with id {qid}")
        item.update(at=at, status="pending"); item.pop("error", None)
        return item
    return edit_queue(change)


def cancel(qid):
    def change(q):
        if any(i["id"] == qid and i["status"] == "publishing" for i in q):
            raise SystemExit("that post is publishing right now")
        n = len(q); q[:] = [i for i in q if i["id"] != qid]
        return {"removed": n - len(q)}
    return edit_queue(change)


def due(q, now):
    return [p for p in q if p["status"] == "pending" and datetime.fromisoformat(p["at"]) <= now]


def run_due():
    def claim(q):
        items = due(q, datetime.now())
        for p in items:
            p["status"] = "publishing"  # claimed under the lock: no other run can pick it up
        return [dict(p) for p in items]

    out = []
    for p in edit_queue(claim):
        try:
            res = {"media_id": publish(p["type"], p["media"], p["caption"]), "status": "done",
                   "published": datetime.now().isoformat(timespec="seconds")}
        except (SystemExit, Exception) as e:  # any error, or the post stays "publishing" forever
            res = {"status": "failed", "error": str(e) or type(e).__name__}
        edit_queue(lambda q: [i.update(res) for i in q if i["id"] == p["id"]])
        out.append({"id": p["id"], "type": p["type"], "at": p["at"], **res})
    return out


def refresh_token():
    if unified():
        return {"refreshed": False, "note": "Unified Login tokens aren't renewed this way; their expiry is set in your "
                                            "Meta app's login configuration. If it expires, generate a new one."}
    r = api("GET", "https://graph.instagram.com/refresh_access_token", grant_type="ig_refresh_token")
    set_env("IG_TOKEN", r["access_token"])
    return {"refreshed": True, "expires_in_days": round(r.get("expires_in", 0) / 86400)}


# ---------- comments / DMs ----------
def comments_of(media_id):
    # shortcut: first 100 top-level comments per post; add paging if a post ever gets more
    return api("GET", f"{media_id}/comments", limit=100, fields="id,text,username,timestamp,replies{username}")["data"]


def unanswered(comments, username):
    return [c for c in comments if c.get("username") != username
            and not any(r.get("username") == username for r in c.get("replies", {}).get("data", []))]


def open_comments(n_posts):
    out = []
    for p in recent_media(n_posts):
        if todo := unanswered(comments_of(p["id"]), me()["username"]):
            out.append({"media_id": p["id"], "permalink": p.get("permalink"), "caption": (p.get("caption") or "")[:120],
                        "comments": [{k: c.get(k) for k in ("id", "username", "text", "timestamp")} for c in todo]})
    return out


def conversations():
    return api("GET", f"{me()['user_id']}/conversations", platform="instagram",
               fields="participants,updated_time,messages.limit(5){id,from,message,created_time}")["data"]


def send_dm(target, text, comment=False):
    if not (text or "").strip():
        raise SystemExit("message is empty")
    recipient = {"comment_id": target} if comment else {"id": target}
    return api("POST", f"{me()['user_id']}/messages", recipient=json.dumps(recipient), message=json.dumps({"text": text}))


def keyword_hit(text, kw):
    return re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text or "", re.I) is not None


def parse_ts(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")


def validate_rules(rules):
    if not isinstance(rules, list):
        raise SystemExit("automations must be a list")
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict) or not str(r.get("keyword", "")).strip() or not str(r.get("dm", "")).strip():
            raise SystemExit(f"rule {i}: needs a keyword and a DM message")
        if not re.search(r"\w", r["keyword"]):  # a keyword like "." would match almost every message
            raise SystemExit(f"rule {i}: the keyword needs at least one letter or number")
        if r.get("media_id") and not str(r["media_id"]).isdigit():
            raise SystemExit(f"rule {i}: the post ID must be a number. Leave it empty to cover all recent posts")
        if r.get("trigger", "comment") not in ("comment", "dm"):
            raise SystemExit(f"rule {i}: trigger must be comment or dm")
        rep = r.get("reply")
        if rep is not None and not (isinstance(rep, str) or (isinstance(rep, list) and all(isinstance(x, str) for x in rep))):
            raise SystemExit(f"rule {i}: reply must be text or a list of texts")
        for text in [r["dm"]] + ([rep] if isinstance(rep, str) else rep or []):
            if bad := [p for p in re.findall(r"\{+[^{}]*\}+", text) if p != "{username}"]:  # catches {{first_name}} before it reaches a lead
                raise SystemExit(f"rule {i}: {bad[0]} can't be filled in. The only placeholder is {{username}}")
    return rules


def personalise(text, username):
    return text.replace("{username}", username or "there")


def save_rules(rules):
    save_json(AUTOS, validate_rules(rules))
    return rules


def run_automations():
    """Keyword automations. Comment rules: private DM + public reply. DM rules: auto-reply to a DM.
    Each comment or message fires at most once (marked handled before sending), and each person gets a
    keyword's DM only once, whether they comment it or DM it; repeats are skipped and logged."""
    rules = validate_rules(load_json(AUTOS, []))
    state = load_json(STATE, {})
    out = []

    def mark(kind, item_id):
        state[kind] = sorted(set(state.get(kind, [])) | {item_id})
        save_json(STATE, state)

    def first_time(rule, username):
        """Claim this keyword for this person. None if they already got it; "" if there's no username to track."""
        if not username:
            return ""
        key = f"{rule['keyword'].strip().lower()}|{username.lower()}"
        if key in state.get("sent_to", []):
            return None
        mark("sent_to", key)
        return key

    def release(key):  # the send failed: let their next try go through
        if key:
            state["sent_to"] = [k for k in state.get("sent_to", []) if k != key]
            save_json(STATE, state)

    crules = [r for r in rules if r.get("trigger", "comment") == "comment"]
    if crules:
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)  # Instagram's private-reply window
        for post in recent_media(10):
            here = [r for r in crules if r.get("media_id") in (None, "", post["id"])]
            for c in unanswered(comments_of(post["id"]), me()["username"]) if here else []:
                rule = next((r for r in here if keyword_hit(c.get("text"), r["keyword"])), None)
                if not rule or c["id"] in state.get("handled", []) or parse_ts(c["timestamp"]) < cutoff:
                    continue
                mark("handled", c["id"])
                res = {"trigger": "comment", "comment_id": c["id"], "username": c.get("username"), "keyword": rule["keyword"]}
                if (key := first_time(rule, c.get("username"))) is None:
                    res["skipped"] = "already sent to them"; out.append(res)
                    continue
                try:
                    send_dm(c["id"], personalise(rule["dm"], c.get("username")), comment=True); res["dm"] = "sent"
                except SystemExit as e:
                    res["error"] = str(e); release(key)
                else:
                    try:
                        if rep := rule.get("reply"):
                            api("POST", f"{c['id']}/replies", message=personalise(random.choice(rep) if isinstance(rep, list) else rep, c.get("username")))
                            res["reply"] = "sent"
                    except SystemExit as e:  # the DM already went out, so they stay marked as sent
                        res["error"] = str(e)
                out.append(res)

    drules = [r for r in rules if r.get("trigger") == "dm"]
    if drules:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)  # Instagram's messaging window
        for conv in conversations():
            msgs = conv.get("messages", {}).get("data", [])
            m = msgs[0] if msgs else None  # newest first
            if not m or m.get("from", {}).get("username") == me()["username"] or m["id"] in state.get("handled_dm", []):
                continue
            rule = next((r for r in drules if keyword_hit(m.get("message"), r["keyword"])), None)
            if not rule or parse_ts(m["created_time"]) < cutoff:
                continue
            mark("handled_dm", m["id"])
            res = {"trigger": "dm", "message_id": m["id"], "username": m["from"].get("username"), "keyword": rule["keyword"]}
            if (key := first_time(rule, m["from"].get("username"))) is None:
                res["skipped"] = "already sent to them"; out.append(res)
                continue
            try:
                send_dm(m["from"]["id"], personalise(rule["dm"], m["from"].get("username"))); res["dm"] = "sent"
            except SystemExit as e:
                res["error"] = str(e); release(key)
            out.append(res)
    return out


# ---------- phone alerts (Telegram) ----------
def telegram(method, **params):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("no Telegram bot token: add it in Settings")
    req = request.Request(f"https://api.telegram.org/bot{token}/{method}", data=json.dumps(params).encode(),
                          headers={"Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())["result"]
    except error.HTTPError as e:  # never echo the URL: it contains the bot token
        raise SystemExit(f"Telegram: {json.loads(e.read() or b'{}').get('description', e.code)}")
    except error.URLError as e:
        raise SystemExit(f"Telegram unreachable: {e.reason}")


def telegram_code():
    """Pairing code shown in Settings. Anyone can find and message a bot, so only the chat that sends this code gets linked."""
    return hashlib.sha256(b"pair:" + os.environ.get("TELEGRAM_BOT_TOKEN", "").encode()).hexdigest()[:12]


def connect_telegram():
    """Link the private chat that sent the bot the pairing code, then send a test message."""
    chats = [u["message"]["chat"] for u in telegram("getUpdates") if u.get("message", {}).get("chat", {}).get("type") == "private"
             and (u["message"].get("text") or "").strip().lower() == telegram_code()]
    if not chats:
        raise SystemExit(f"send this code to your bot in Telegram, then click Connect again: {telegram_code()}")
    chat = chats[-1]
    set_env("TELEGRAM_CHAT_ID", str(chat["id"]))
    telegram("sendMessage", chat_id=chat["id"], text="Connected. I'll message you here when an Instagram comment or DM needs a reply.")
    return {"connected": True, "name": " ".join(filter(None, (chat.get("first_name"), chat.get("last_name")))) or chat.get("username")}


def alert_new(every=25):
    """One Telegram message per comment or DM waiting on a reply, once each, so you can swipe-reply to it.
    Runs on every scheduler pass (30 seconds); Instagram reported ~1% of its rate limit used at this pace."""
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not (os.environ.get("TELEGRAM_BOT_TOKEN") and chat):
        return []
    state = load_json(STATE, {})
    if time.time() - state.get("alert_checked", 0) < every:
        return []
    state["alert_checked"] = time.time()
    save_json(STATE, state)
    seen = set(state.get("alerted", [])) | set(state.get("handled", [])) | set(state.get("handled_dm", []))
    new = []
    for post in open_comments(5):  # shortcut: newest 5 posts only; raise if old posts still get comments
        for c in post["comments"]:
            if c["id"] not in seen:
                new.append(({"kind": "comment", "id": c["id"], "username": c.get("username")},
                            f'Comment from @{c.get("username")} on "{post["caption"][:50]}":\n{c.get("text")}\n\n'
                            'Reply to this message to answer publicly, or start with "dm:" to answer privately.'))
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)  # after 24h Instagram blocks the reply anyway
    for conv in conversations():
        m = (conv.get("messages", {}).get("data") or [None])[0]  # newest first
        if m and m.get("from", {}).get("username") != me()["username"] and m["id"] not in seen and parse_ts(m["created_time"]) >= cutoff:
            new.append(({"kind": "dm", "id": m["id"], "to": m["from"]["id"], "username": m["from"].get("username")},
                        f'DM from @{m["from"].get("username")}:\n{m.get("message") or "(a photo, shared post, voice note or sticker)"}\n\n'
                        "Reply to this message to DM them back."))
    for target, text in new:
        sent = telegram("sendMessage", chat_id=chat, text=text[:4000], disable_web_page_preview=True)
        state = load_json(STATE, {})  # mark each only after its send, so a Telegram outage retries next time
        state["alerted"] = (state.get("alerted", []) + [target["id"]])[-2000:]
        state["tg_map"] = dict(list({**state.get("tg_map", {}), str(sent["message_id"]): target}.items())[-300:])
        save_json(STATE, state)
    return [t["id"] for t, _ in new]


def telegram_replies():
    """Your swipe-replies to alerts in Telegram, sent to Instagram. Only the linked chat is obeyed."""
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not (os.environ.get("TELEGRAM_BOT_TOKEN") and chat):
        return []
    out = []
    for u in telegram("getUpdates", offset=load_json(STATE, {}).get("tg_offset", 0), timeout=0, allowed_updates=["message"]):
        state = load_json(STATE, {})
        state["tg_offset"] = u["update_id"] + 1
        save_json(STATE, state)  # advance first: a crash mid-send never sends the same reply twice
        m = u.get("message") or {}
        text = (m.get("text") or "").strip()
        if str(m.get("chat", {}).get("id")) != chat or not text or text.startswith("/"):
            continue  # strangers, photos and /start are ignored
        target = state.get("tg_map", {}).get(str((m.get("reply_to_message") or {}).get("message_id")))
        if not target:
            telegram("sendMessage", chat_id=chat, reply_to_message_id=m["message_id"], text=(
                "Nothing sent: I can't tell who that message was for (it's from before replies were switched on, or isn't one of "
                "my alerts). Reply to an alert that ends with \"Reply to this message...\"." if m.get("reply_to_message") else
                "Nothing sent. To answer someone, swipe left on their alert and type your reply there."))
            continue
        private = target["kind"] == "dm" or text.lower().startswith("dm:")
        body = text[3:].strip() if text.lower().startswith("dm:") else text
        res = {"to": target["username"], "as": "dm" if private else "public reply"}
        try:
            if not body:
                raise SystemExit("the reply is empty")
            if target["kind"] == "dm":
                send_dm(target["to"], body)
            elif private:
                send_dm(target["id"], body, comment=True)
            else:
                api("POST", f"{target['id']}/replies", message=body)
            note = f"Sent to @{target['username']} as a {res['as']}."
        except SystemExit as e:
            res["error"] = str(e)
            hint = {"dm": " Instagram only allows DMs within 24 hours of their last message.",
                    "comment": " Private replies to a comment work for 7 days."}[target["kind"]] if private else ""
            note = f"Not sent: {e}.{hint}"
        out.append(res)
        telegram("sendMessage", chat_id=chat, text=note, reply_to_message_id=m["message_id"])
    return out


def prune_media(days=7):
    """Delete self-hosted media older than `days` that no unpublished post still needs. Returns files removed."""
    if not MEDIA.exists():
        return 0
    keep = {u.rsplit("/", 1)[-1] for i in load_json(QUEUE, []) if i["status"] != "done" for u in i["media"]}
    old = [f for f in MEDIA.iterdir() if f.name not in keep and time.time() - f.stat().st_mtime > days * 86400]
    for f in old:
        f.unlink(missing_ok=True)
    return len(old)


def tick():
    """Run every 30 seconds or few minutes: refresh token weekly, publish due posts, run keyword automations."""
    try:
        with file_lock("tick", stale=1800, wait=0):
            out = {"at": datetime.now().isoformat(timespec="seconds")}
            steps = [("published", run_due), ("automations", run_automations if AUTOS.exists() else list),
                     ("replies_from_telegram", telegram_replies),
                     ("alerted", alert_new), ("media_pruned", prune_media)]
            # long-lived tokens die after 60 days; refresh weekly so automation never silently stops
            if not unified() and ENV.exists() and time.time() - ENV.stat().st_mtime > 7 * 86400:
                steps.insert(0, ("token", refresh_token))
            for name, fn in steps:
                try:
                    out[name] = fn()
                except SystemExit as e:
                    out[name] = {"error": str(e)}
    except SystemExit:
        return {"skipped": "another run is in progress"}
    if any(out[k] for k in out if k != "at"):  # log only runs that did something, so the log stays small
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
    return out


# ---------- analytics ----------
def metric_value(m):
    if "total_value" in m:
        return m["total_value"].get("value", m["total_value"])
    return m["values"][0]["value"] if m.get("values") else None


def media_insights(mid, reel=False):
    metrics = MEDIA_METRICS + (REEL_METRICS if reel else ())
    try:
        return {m["name"]: metric_value(m) for m in api("GET", f"{mid}/insights", metric=",".join(metrics))["data"]}
    except SystemExit:  # not every media type supports every metric: fall back to one at a time
        out = {}
        for name in metrics:
            try:
                out.update({m["name"]: metric_value(m) for m in api("GET", f"{mid}/insights", metric=name)["data"]})
            except SystemExit:
                pass
        return out


def recent_media(n, with_insights=False):
    posts = api("GET", f"{me()['user_id']}/media", limit=n,
                fields="id,caption,media_type,media_product_type,media_url,thumbnail_url,permalink,timestamp,"
                       "like_count,comments_count")["data"]
    if with_insights:
        for p in posts:
            p["insights"] = media_insights(p["id"], p.get("media_product_type") == "REELS")
    return posts


def account_stats(days):
    uid, until = me()["user_id"], int(time.time())
    out = {"days": days, "followers": me().get("followers_count")}
    for name in ACCOUNT_METRICS:
        try:
            d = api("GET", f"{uid}/insights", metric=name, period="day", metric_type="total_value",
                    since=until - days * 86400, until=until)["data"]
            out[name] = metric_value(d[0]) if d else None
        except SystemExit as e:
            out[name] = f"unavailable: {e}"
    try:
        d = api("GET", f"{uid}/insights", metric="online_followers", period="lifetime")["data"]
        out["online_followers_by_hour"] = metric_value(d[0]) if d else None
    except SystemExit as e:
        out["online_followers_by_hour"] = f"unavailable: {e}"
    return out


def quota():
    return api("GET", f"{me()['user_id']}/content_publishing_limit", fields="quota_usage,config")


def discover(handles, n=25):
    """Public stats of other business/creator accounts. Needs a Facebook-Login token (FB_TOKEN): see README."""
    tok = os.environ.get("FB_TOKEN") or (os.environ.get("IG_TOKEN") if unified() else None)
    if not tok:
        raise SystemExit("FB_TOKEN missing: competitor discovery needs it (README.md, optional step)")
    igid = os.environ.get("FB_IG_ID") or (me()["user_id"] if unified() and not os.environ.get("FB_TOKEN") else None) or next(
        (p["instagram_business_account"]["id"] for p in
         api("GET", f"{FB}/me/accounts", _token=tok, fields="instagram_business_account")["data"]
         if p.get("instagram_business_account")), None)
    if not igid:
        raise SystemExit("no Instagram account linked to your Facebook Pages; set FB_IG_ID")
    out = []
    for h in (h.strip().lstrip("@") for h in handles):
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", h):
            out.append({"username": h, "error": "not a valid Instagram handle"})
            continue
        try:
            bd = api("GET", f"{FB}/{igid}", _token=tok, fields=(
                f"business_discovery.username({h}){{username,followers_count,media_count,media.limit({int(n)})"
                "{caption,like_count,comments_count,media_type,media_product_type,permalink,timestamp}}"))["business_discovery"]
        except SystemExit as e:
            out.append({"username": h, "error": f"{e} (personal accounts can't be looked up)"})
            continue
        f = bd.get("followers_count") or 1
        posts = bd.get("media", {}).get("data", [])
        for p in posts:
            p["engagement_rate_pct"] = round((p.get("like_count", 0) + p.get("comments_count", 0)) / f * 100, 2)
        posts.sort(key=lambda p: p["engagement_rate_pct"], reverse=True)
        out.append({"username": bd["username"], "followers": bd.get("followers_count"),
                    "media_count": bd.get("media_count"), "posts_best_first": posts})
    return out


# ---------- CLI ----------
def caption_arg(a):
    return Path(a.caption_file).read_text(encoding="utf-8").strip() if a.caption_file else (a.caption or "")


def main():
    load_env()
    p = argparse.ArgumentParser(prog="ig", description="Instagram Graph API CLI (see README.md)")
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("me", help="profile info")
    x = s.add_parser("media", help="recent posts"); x.add_argument("n", type=int, nargs="?", default=12)
    x.add_argument("--insights", action="store_true", help="add reach, views, saves, shares per post, plus skip rate and watch time for reels")
    x = s.add_parser("stats", help="account analytics"); x.add_argument("--days", type=int, default=28, choices=range(1, 31))
    s.add_parser("limit", help="API publishing quota used in the last 24h")
    x = s.add_parser("comments", help="unanswered comments on recent posts"); x.add_argument("n", type=int, nargs="?", default=10)
    x = s.add_parser("reply", help="reply to a comment"); x.add_argument("comment_id"); x.add_argument("text")
    x = s.add_parser("comment", help="comment on your own post"); x.add_argument("media_id"); x.add_argument("text")
    x = s.add_parser("hide", help="hide a comment (reversible)"); x.add_argument("comment_id")
    x.add_argument("--unhide", action="store_true")
    s.add_parser("dms", help="recent DM conversations")
    x = s.add_parser("dm", help="send a DM (only within 24h of their last message)")
    x.add_argument("to", help="user id, or comment id with --comment"); x.add_argument("text")
    x.add_argument("--comment", action="store_true", help="private reply to a comment (within 7 days)")
    x = s.add_parser("upload", help="upload a local file, print its public URL"); x.add_argument("file")
    for name in ("publish", "schedule"):
        x = s.add_parser(name, help="post now" if name == "publish" else "queue a post (no --at = draft)")
        x.add_argument("--type", required=True, choices=TYPES)
        x.add_argument("--media", required=True, help="URLs or local files, comma-separated for carousel")
        x.add_argument("--caption"); x.add_argument("--caption-file")
        if name == "schedule":
            x.add_argument("--at", help='local time "YYYY-MM-DD HH:MM"; leave out to save a draft')
    x = s.add_parser("set-time", help="schedule a draft or retry a failed post"); x.add_argument("id"); x.add_argument("at")
    s.add_parser("queue", help="list scheduled posts and drafts")
    x = s.add_parser("cancel", help="remove a queued post"); x.add_argument("id")
    s.add_parser("tick", help="publish due posts + run automations (the dashboard does this every 30 seconds)")
    s.add_parser("refresh", help="refresh the 60-day token now")
    x = s.add_parser("discover", help="public stats of other accounts (needs FB_TOKEN)")
    x.add_argument("handles", nargs="+"); x.add_argument("--n", type=int, default=25)
    a = p.parse_args()

    if a.cmd == "me": out = me()
    elif a.cmd == "media": out = recent_media(a.n, a.insights)
    elif a.cmd == "stats": out = account_stats(a.days)
    elif a.cmd == "limit": out = quota()
    elif a.cmd == "comments": out = open_comments(a.n)
    elif a.cmd == "reply": out = api("POST", f"{a.comment_id}/replies", message=a.text)
    elif a.cmd == "comment": out = api("POST", f"{a.media_id}/comments", message=a.text)
    elif a.cmd == "hide": out = api("POST", a.comment_id, hide="false" if a.unhide else "true")
    elif a.cmd == "dms": out = conversations()
    elif a.cmd == "dm": out = send_dm(a.to, a.text, a.comment)
    elif a.cmd == "upload": out = {"url": upload(a.file)}
    elif a.cmd == "publish":
        cap = caption_arg(a); validate_caption(cap)
        out = {"media_id": publish(a.type, resolve_media(a.media.split(",")), cap)}
    elif a.cmd == "schedule": out = add_to_queue(a.type, a.media.split(","), caption_arg(a), a.at)
    elif a.cmd == "set-time": out = set_time(a.id, a.at)
    elif a.cmd == "queue": out = sorted(load_json(QUEUE, []), key=lambda i: i.get("at") or "9999")
    elif a.cmd == "cancel": out = cancel(a.id)
    elif a.cmd == "tick": out = tick()
    elif a.cmd == "refresh": out = refresh_token()
    elif a.cmd == "discover": out = discover(a.handles, a.n)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
