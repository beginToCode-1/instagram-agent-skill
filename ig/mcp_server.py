#!/usr/bin/env python3
"""RevGrit Instagram MCP server (stdio, JSON-RPC 2.0). Gives Claude every Instagram action as a tool.
Registered for this project in .mcp.json; for Claude Desktop see README.md. Stdlib only.
Claude asks before each tool call unless you allow it, so nothing posts without your yes."""
import json, sys, traceback
from datetime import datetime
from pathlib import Path
import ig, write, carousel

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
LIST = {"type": "array", "items": S}
TYPE = {"type": "string", "enum": list(ig.TYPES)}


def tool(name, desc, props=None, required=(), run=None):
    return {"name": name, "description": desc, "run": run,
            "inputSchema": {"type": "object", "properties": props or {}, "required": list(required)}}


def render_slides(a):
    name = a.get("name") or datetime.now().strftime("%Y%m%d-%H%M%S")
    if not all(c.isalnum() or c in "-_" for c in name):
        raise SystemExit("name: letters, numbers, - and _ only")
    return carousel.render({"handle": a.get("handle", ""), "slides": a["slides"]}, ig.DATA / "out" / name)


TOOLS = [
    tool("get_profile", "The connected Instagram account: username, bio, website, followers, post count.",
         run=lambda a: (ig.reset_me(), ig.me())[1]),
    tool("get_publishing_quota", "How many API posts were used in the last 24h (Instagram allows 100).", run=lambda a: ig.quota()),
    tool("list_recent_posts", "Recent posts with likes, comments, permalink; insights=true adds reach, views, saves, shares, plus skip rate (first 3 s) and average watch time (ms) for reels.",
         {"n": I, "insights": B}, run=lambda a: ig.recent_media(a.get("n", 12), a.get("insights", False))),
    tool("get_account_stats", "Account analytics over 1-30 days: reach, views, engagement, link taps, follows, online followers by hour.",
         {"days": I}, run=lambda a: ig.account_stats(max(1, min(30, a.get("days", 28))))),
    tool("list_unanswered_comments", "Comments on the last N posts that the account hasn't replied to.",
         {"posts": I}, run=lambda a: ig.open_comments(a.get("posts", 10))),
    tool("reply_to_comment", "Post a public reply to a comment.", {"comment_id": S, "text": S}, ["comment_id", "text"],
         lambda a: ig.api("POST", f"{a['comment_id']}/replies", message=a["text"])),
    tool("hide_comment", "Hide (or unhide with hide=false) a comment. Use for spam only.", {"comment_id": S, "hide": B}, ["comment_id"],
         lambda a: ig.api("POST", a["comment_id"], hide="false" if a.get("hide") is False else "true")),
    tool("comment_on_own_post", "Add a comment to one of the account's own posts (the API can't comment on other accounts).",
         {"media_id": S, "text": S}, ["media_id", "text"], lambda a: ig.api("POST", f"{a['media_id']}/comments", message=a["text"])),
    tool("list_dm_conversations", "Recent DM conversations with their last 5 messages.", run=lambda a: ig.conversations()),
    tool("send_dm", "Send a DM to a user id (only within 24h of their last message), or a private reply to a comment_id (within 7 days).",
         {"recipient_id": S, "comment_id": S, "text": S}, ["text"],
         lambda a: ig.send_dm(a["comment_id"], a["text"], comment=True) if a.get("comment_id")
         else ig.send_dm(a.get("recipient_id", ""), a["text"])),
    tool("upload_media", "Upload a local image or video to the media host and get its public URL.", {"file_path": S}, ["file_path"],
         lambda a: {"url": ig.upload(a["file_path"])}),
    tool("publish_now", "Publish immediately. type: image | reel | carousel | story. media: public URLs or local file paths (carousel 2-20, in order).",
         {"type": TYPE, "media": LIST, "caption": S}, ["type", "media"],
         lambda a: (ig.validate_caption(a.get("caption", "")),
                    {"media_id": ig.publish(a["type"], ig.resolve_media(a["media"]), a.get("caption", ""))})[1]),
    tool("schedule_post", "Queue a post for a local time 'YYYY-MM-DD HH:MM', or save it as a draft when 'at' is left out. Published by the dashboard's scheduler or `ig.py tick`.",
         {"type": TYPE, "media": LIST, "caption": S, "at": S}, ["type", "media"],
         lambda a: ig.add_to_queue(a["type"], a["media"], a.get("caption", ""), a.get("at"))),
    tool("list_queue", "Scheduled posts, drafts, published and failed items.",
         run=lambda a: sorted(ig.load_json(ig.QUEUE, []), key=lambda i: i.get("at") or "9999")),
    tool("set_post_time", "Schedule a draft, move a pending post, or retry a failed one.", {"id": S, "at": S}, ["id", "at"],
         lambda a: ig.set_time(a["id"], a["at"])),
    tool("cancel_post", "Remove a post from the queue.", {"id": S}, ["id"], lambda a: ig.cancel(a["id"])),
    tool("run_scheduler_now", "Publish anything due and run the keyword automations right now.", run=lambda a: ig.tick()),
    tool("get_automations", "The keyword automations (comment-to-DM and DM auto-replies).", run=lambda a: ig.load_json(ig.AUTOS, [])),
    tool("save_automations", "Replace the automation rules. Each rule: {trigger: 'comment'|'dm', keyword, dm, reply?: text or list (comment rules: public reply), media_id?: limit to one post}. Write {username} in dm or reply to insert the person's handle; no other placeholders.",
         {"rules": {"type": "array", "items": {"type": "object"}}}, ["rules"], lambda a: ig.save_rules(a["rules"])),
    tool("render_slides", "Render 1080x1350 JPEG slides in the RevGrit Pro style. slides: [{title, body?, theme?: dark|light|brand}]; body lines starting '- ' become bullets. Returns file paths for publish_now/schedule_post.",
         {"slides": {"type": "array", "items": {"type": "object"}}, "handle": S, "name": S}, ["slides"], render_slides),
    tool("check_caption", "Check a caption: text visible before '... more', length, hashtags, AI phrases, invisible characters.",
         {"caption": S}, ["caption"], lambda a: write.check(a["caption"])),
    tool("clean_text", "Strip invisible watermark characters and em dashes, and list AI phrases to rewrite.", {"text": S}, ["text"],
         lambda a: (lambda t: {"text": t[0], **t[1], "ai_phrases": write.flags(t[0])})(write.clean(a["text"]))),
    tool("score_hooks", "Score hooks 0-100 (catches weak hooks; does not predict winners).", {"hooks": LIST}, ["hooks"],
         lambda a: sorted((write.score_hook(h) for h in a["hooks"]), key=lambda r: -r["score"])),
    tool("discover_accounts", "Public stats and best posts of other business/creator accounts (needs FB_TOKEN).",
         {"handles": LIST, "n": I}, ["handles"], lambda a: ig.discover(a["handles"], a.get("n", 25))),
    tool("read_brand", "RevGrit Pro's brand facts and voice (ig/brand.md). Read before writing any content.",
         run=lambda a: (ig.HERE / "brand.md").read_text(encoding="utf-8")),
]
BY_NAME = {t["name"]: t for t in TOOLS}


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if method == "initialize":
        result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "revgrit-instagram", "version": "1.0.0"}}
    elif method == "tools/list":
        result = {"tools": [{k: t[k] for k in ("name", "description", "inputSchema")} for t in TOOLS]}
    elif method == "tools/call":
        p = msg.get("params", {})
        t = BY_NAME.get(p.get("name"))
        if not t:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {p.get('name')}"}}
        try:
            out = t["run"](p.get("arguments") or {})
            text, err = out if isinstance(out, str) else json.dumps(out, indent=2, ensure_ascii=False), False
        except SystemExit as e:
            text, err = str(e), True
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            text, err = f"{type(e).__name__}: {e}", True
        result = {"content": [{"type": "text", "text": text}], "isError": err}
    elif method == "ping":
        result = {}
    elif mid is None:
        return None  # notification (e.g. notifications/initialized): no reply
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    ig.load_env()
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
