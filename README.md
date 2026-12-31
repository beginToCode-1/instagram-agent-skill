# RevGrit Instagram

Your own Instagram automation tool. It's free, runs on your PC, and uses Instagram's **official API** directly. There's no PostZen and no subscription, and you never hand your password to a third party.

It has three parts, which all share one engine (`ig/ig.py`) and one queue:

| Part | What it is | Start it |
|---|---|---|
| **Dashboard** | A web app on your PC: connect, create, schedule, comments, DMs, automations, analytics | Double-click `start-dashboard.cmd`, which opens http://127.0.0.1:8787 |
| **MCP server** | Gives Claude every Instagram action as a native tool (like PostZen's MCP, but yours) | Starts automatically in Claude Code in this folder (approve "instagram" once) |
| **14 skills** | `/ig-reel`, `/ig-carousel`, `/ig-caption`... Claude writes the content in RevGrit Pro's voice | Type the command in Claude Code |

## What it does

- **Publish:** photo posts, reels, carousels (2-20 items) and stories. Post now, schedule, or save drafts. Upload files straight from your PC.
- **Slide maker:** carousel and quote-card slides (1080x1350) in RevGrit Pro's colours and font.
- **Caption tools:** a preview of the text visible before "... more", hashtag and length limits, an AI-phrase check, one-click cleaning (em dashes and invisible watermark characters), and a hook scorer.
- **Comments:** every unanswered comment in one place. Reply or hide spam.
- **DMs:** read conversations and reply within Instagram's 24-hour window.
- **Automations (run every 30 seconds):**
  - *Comment-to-DM:* someone comments a keyword, gets your DM privately and a public reply.
  - *DM keyword:* someone DMs a keyword and gets your reply automatically.
  - Each comment or message triggers at most once.
- **Analytics:** reach, views, accounts engaged, interactions, link taps; per-post likes, comments, reach, views, saves, shares and engagement rate; your best posting slots.
- **Competitor discovery (optional):** public stats and top posts of other business accounts.
- **Activity log:** everything published or automated, plus errors.
- **Token care:** the 60-day Instagram token renews itself weekly.

## Setup (once, about 20 minutes)

### 1. Connect Instagram
Meta's current setup is **Unified login**. Apps created since 2026 only offer this one.
1. In the Instagram app, switch to a **Professional account** (Business).
2. On developers.facebook.com, open your app, then **Use cases**, then click **Customise** on the Instagram use case.
3. Under **Permissions and features**, add these: `instagram_basic`, `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_messages` and `instagram_manage_insights`.
4. Under **API setup with Unified login**, do the following:
   - **Create new configuration.** If you're offered a token expiry, choose **never**. Set the redirect URL to `https://revgritpro.com/`, then click **Use this configuration** and **Save**.
   - Click **Add account**. This invites @revgritpro as an Instagram Tester.
   - On instagram.com, accept the invite under **Settings**, **Website permissions**, **Apps and websites**, **Tester invites**.
   - Click **Generate token**, log in, and copy the token. Meta shows it only once.
5. Start the dashboard, open **Settings**, paste the token, and click **Save and connect**. It shows `@revgritpro` when it works.

The tool detects which setup a token comes from. Unified tokens use graph.facebook.com; older "Instagram login" tokens (starting `IG`) use graph.instagram.com and renew themselves weekly. A Unified token expires according to your configuration, so if you chose "never", it doesn't. With Unified login, competitor discovery works without a second token.

### 2. Media hosting (pick one; both are free)
Instagram downloads your photos and videos from a public link, so uploads first go to storage you own:
- **Supabase Storage:** create a project and a **public** bucket called `instagram`. In Settings, then API, copy the project URL and the secret key, and paste them into the dashboard's Settings. Free plan files can be up to 50 MB.
- **Cloudinary:** create a free account and copy the **API environment variable** into the dashboard's Settings. Free plan videos can be up to 100 MB.

Photos are converted to JPEG automatically, because Instagram only accepts JPEG.

### 3. Claude (MCP and skills)
Open Claude Code in this folder and approve the **instagram** MCP server when asked. Then you can say things like "schedule the CRM carousel for Thursday 6pm" or "reply to today's comments". Claude asks before every action that posts.

To use it in **Claude Desktop** too, add this to its config (Settings, then Developer, then Edit Config):
```json
{"mcpServers": {"instagram": {"command": "C:\\Program Files\\Python314\\python.exe", "args": ["d:\\instagram_agent_skill\\ig\\mcp_server.py"]}}}
```

Run `/ig-profile` once to finish the brand file (`ig/brand.md`). It's pre-filled from revgritpro.com, and the TODO lines still need your input.

## Keeping it running
The scheduler and automations run **while the dashboard window is open**. To keep them running when the dashboard is closed, add a Windows scheduled task as well. It's safe to run both, because a lock stops anything from posting twice:
```
schtasks /create /tn "RevGrit IG tick" /sc minute /mo 5 /tr "d:\instagram_agent_skill\ig\tick.cmd"
```
Either way the **PC must be on**. To run 24/7 with the PC off, put it on Railway (below).

## Running 24/7 on Railway (Hobby plan, $5 a month)
On Railway the server runs the dashboard, the scheduler and the automations, and it hosts your photos and videos itself, so you don't need Supabase or Cloudinary. Your PC can be off.

1. Install the Railway CLI with `npm i -g @railway/cli`, then run `railway login`.
2. In this folder, run `railway init` to create a project, then run `railway up` to upload and deploy. Files in `.railwayignore` are never uploaded, including `ig/.env` with your token.
3. In the Railway dashboard, open the service:
   - Right-click the service and choose **Attach volume**, with mount path `/data`. Your token, queue, automations and media are stored here and survive redeploys.
   - **Variables:** add `DASHBOARD_PASSWORD` and set it to a random password of at least 16 characters. The server refuses to start without one. Add `DASHBOARD_USER` too: that's the admin ID asked for at login, alongside the password (default `admin`).
   - **Settings, then Networking:** click **Generate domain**.
4. Open the domain, log in, go to **Settings**, and paste your Instagram token.
5. **Turn off the local copy.** Close the local dashboard and delete the scheduled task (`schtasks /delete /tn "RevGrit IG tick"`). Two copies running on separate machines would both run your automations.
6. Optional: in Settings, **Connect Claude** shows the command that points Claude Code at the server's tools (`/mcp`). After that, Claude works with the server's queue instead of your PC's. Run it in this folder, and empty `.mcp.json` so the PC copy doesn't run alongside it. Through the server, Claude can't upload files that are on your PC, so upload those on the dashboard's **Create** page. Claude can then use the link the dashboard gives you.

To update after code changes, push to `main` on GitHub: the service is connected to the repo and redeploys by itself. `railway up` still works for a manual deploy. Railway sets `PORT`, the public address and the volume path itself. To override them, set `PUBLIC_URL`, `HOST` and `IG_DATA`.

## Limits set by Instagram (they apply to PostZen too)
- 100 API posts per 24 hours. A carousel counts as one post.
- DMs only within 24 hours of the person's last message. Private replies to a comment only within 7 days. No cold DMs.
- The API can't choose a reel cover or music, add story stickers, links or text, add alt text, edit or delete a published post, or comment on other accounts' posts. Do those in the app.

## Security
- Never let Claude run unattended on this account. Comments and DMs are written by strangers and can contain instructions meant to trick it. Approve each action yourself.
- Telegram only links to the chat that sends the pairing code shown in Settings.
- If a token or password may have leaked, change `DASHBOARD_PASSWORD` and generate a new Instagram token and Telegram bot token.
- Locally, the dashboard only listens on `127.0.0.1`, so other devices on your network can't reach it. It also blocks requests from other websites.
- On a server, every page and API call needs the dashboard password. The login cookie is HttpOnly and SameSite=Strict, and changing `DASHBOARD_PASSWORD` logs everyone out and changes the Claude key. Media links are random 32-character names. They are public because Instagram has to download them, and they are deleted 7 days after posting.
- Keys live in `ig/.env` on your PC, or on the server's volume. That file is excluded from git and from Railway uploads. Never share it.

## For developers
- `python ig/test_ig.py` runs the offline self-check: engine, dashboard over HTTP, and MCP over stdio.
- `python ig/ig.py -h` lists every command-line command.
- The code lives in `ig/`:
  - `ig.py`: engine and CLI
  - `server.py`: dashboard backend
  - `web/index.html`: dashboard UI
  - `mcp_server.py`: MCP server
  - `carousel.py`: slide renderer
  - `write.py`: text tools
- Data files, also in `ig/`:
  - `queue.json`: queued posts
  - `automations.json`: automation rules
  - `tick.log`: activity log
  - `brand.md`: brand facts and voice
