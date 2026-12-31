---
name: ig-audit
description: Review what the user has already posted on Instagram - engagement by format, saves and shares, consistency, best times, top and bottom posts - and rank fixes by impact. Use when the user asks for an audit, analytics, performance review or "what's working".
---
# Audit

1. Pull data: `python ig/ig.py me`, `python ig/ig.py media 30 --insights`, `python ig/ig.py stats --days 28`. If it isn't connected, ask for screenshots.
2. Compute and show the numbers:
   - Engagement rate per post = (likes + comments) / followers, plus the median by format (REELS / CAROUSEL_ALBUM / IMAGE).
   - **Saves and shares per reach.** These are the strongest signals of content quality.
   - Reel views vs reach (where there are views).
   - For reels: `reels_skip_rate` (share who left in the first 3 seconds, so it judges the hook) and `ig_reels_avg_watch_time` in ms divided by the reel's length (judges the middle). Meta marks both as estimates.
   - Posts per week and the longest gap in 30 days.
   - Best weekday and hour, from the top posts.
   - Top 5 and bottom 5: what differs between them (hook, topic, format, caption length, CTA).
   - Account totals from `stats` (reach, views, profile link taps, follows and unfollows). Skip any that say "unavailable" and mention it.
3. Profile check: the /ig-profile score in short form.
4. Report:
   - **Scorecard** (1-10, one line each): profile, consistency, content mix, hooks, engagement, conversion (link taps, DMs).
   - **Top 5 actions**, ranked by impact, each tied to their own numbers. No generic advice.

5. **Feed the winners back in.** Name the 2 best reels (low skip rate, long watch time, saves, shares, comments), say what they share, and write the hook line for the next reel from that. Under about 5 reels or 100 reach each, call it a hunch, not a finding.

Offer to write that reel with /ig-reel, or turn the actions into next week's plan with /ig-plan.
