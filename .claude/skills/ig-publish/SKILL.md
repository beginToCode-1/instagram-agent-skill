---
name: ig-publish
description: Post to Instagram now, schedule, queue or save drafts (image, reel, carousel, story) through the official API - local files upload automatically. Use when the user wants to post, publish, schedule, queue, draft, or see or cancel scheduled posts.
---
# Publish, schedule, queue, draft

**Nothing posts until the user says yes.** Always show the preview first.

Types: `image` (JPEG, best at 1080x1350), `reel` (MP4/MOV, 9:16, 3s-15min, max 100 MB on the free Cloudinary plan), `carousel` (2-20 images or videos, posted in order), `story` (one image or video; the API can't add stickers, links, music or text).

Media: give local file paths or public URLs, comma-separated for a carousel. Local files are uploaded to the user's Cloudinary account (`CLOUDINARY_URL` in `ig/.env`), and images are converted to JPEG automatically.

1. Collect the type, media, caption (use /ig-caption if there's none; run the clean and check steps) and when (now, a local time "YYYY-MM-DD HH:MM", or draft).
2. Preview: type, each media file, the full caption, the "before ... more" text, and the time. Ask: **"Post this?"** or **"Schedule this for <time>?"**
3. After a yes, with the caption in `ig/caption.txt`:
   - Now: `python ig/ig.py publish --type carousel --media ig/out/x/01.jpg,ig/out/x/02.jpg --caption-file ig/caption.txt`
   - Schedule: `python ig/ig.py schedule --at "2026-12-10 18:00" --type reel --media D:/videos/a.mp4 --caption-file ig/caption.txt`
   - Draft: the same `schedule` command without `--at`. Schedule it later with `python ig/ig.py set-time <id> "2026-12-11 12:00"`.
   Uploads happen at schedule time, so the local file can be moved afterwards.
4. Report the result: the media id, or the queue id and time.

Queue: `python ig/ig.py queue` (statuses: draft, pending, publishing, done, failed with `error`). Retry a failed post with `set-time`, and remove one with `cancel <id>`. Quota: `python ig/ig.py limit` (Instagram allows 100 API posts per 24h; a carousel counts as 1).

Scheduled posts go out while the dashboard is open (`start-dashboard.cmd`, which checks every minute) or while the Windows scheduled task runs `ig\tick.cmd`. Overdue `pending` items mean neither is running. Check `ig/tick.log` or the dashboard's Activity page. The `instagram` MCP tools (publish_now, schedule_post, list_queue...) do the same as these commands, so use whichever is available.

The API can't choose a reel cover or audio, add alt text, edit a published caption, or delete a post. Those happen in the app.
