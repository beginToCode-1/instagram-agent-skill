---
name: ig-plan
description: Plan a week of Instagram posts (days, times, formats, hooks) plus 10 accounts to engage with, and optionally queue the posts. Use when the user wants a content plan, calendar, weekly plan, posting schedule or engagement targets.
---
# Weekly plan

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

1. **Data first** if connected: `python ig/ig.py media 30 --insights` and `python ig/ig.py stats`. The best times are the weekdays and hours of the top posts by saves + shares + comments per reach. Use `online_followers_by_hour` only as a secondary signal (its hours may not be in local time). With no data, default to Tue-Thu 11:00-13:00 or 18:00-20:00 local.
2. **Mix for the week** (default 4-5 feed posts plus daily stories): ~40% teach (CRM, automation, AI how-tos), 25% proof and behind the scenes (process, builds, real client situations), 20% relate and entertain (POV, myths), 15% sell (offer, "start a project"). Shift it toward the user's goal. Reels for reach, carousels for saves, stories for trust and sales.
3. **Table:** Day | Time | Format | Pillar | Hook (from the /ig-reel hooks.md formulas) | CTA | Status.
4. **10 accounts to engage with this week:** a mix of potential clients (service business owners), peers (CRM and automation people), complementary businesses (web, ads and ops agencies), and niche media. Never invent handles. Verify them with `python ig/ig.py discover h1 h2 ...` when `FB_TOKEN` is set. Otherwise list them as "verify" and let the user confirm. For each one, give the reason and a type of comment to leave (see /ig-comment).
5. Offer to draft each post (/ig-reel, /ig-carousel, /ig-caption) and queue it with /ig-publish. A post without media yet becomes a draft: `schedule` without `--at`.
