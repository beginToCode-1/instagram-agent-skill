---
name: ig-viral
description: Find Reels and posts doing well in the user's niche and build a swipe file of what works, or score a draft for viral potential. Use when the user asks for viral ideas, trends, competitor research, a swipe file, or "will this go viral".
---
# Viral research and swipe file

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

## 1. Find what's working in the niche
- Get account handles: ask the user for competitors and accounts in the niche they admire. You can suggest well-known accounts, but **never invent handles**. Every handle gets checked by the command below.
- If `FB_TOKEN` is set in `ig/.env`, run `python ig/ig.py discover handle1 handle2 handle3 --n 25`. This works for business and creator accounts only. It returns likes and comments (not views). Hidden like counts come back as 0.
  - Focus on `media_product_type: "REELS"`. An **outlier** is a post at 2x or more of that account's median engagement rate. Outliers show what the audience wants. Average posts show nothing.
- If discovery isn't set up, ask the user to paste 5-10 reel links with what they see (views, topic, first line), or use web search for recent niche trends and label those as unverified.
- Also check the user's own winners: `python ig/ig.py media 25 --insights`.

## 2. Build the swipe file
Append each outlier to `ig/swipe.md` (create it if missing), newest first:
```
### @handle · 2026-12-09 · REEL · 4.2% ER (3.1x median)
Link: <permalink>
Hook: <first line / opening>
Format: talking head | screen recording | carousel | ...
Why it worked: <one line: which lever>
Our version: <one RevGrit Pro angle>
```
Levers: share trigger ("send this to your ops manager"), save trigger (reference value), contrarian take, curiosity gap, specific numbers, before/after, mistakes list, myth vs fact, POV, behind the scenes.

## 3. Ideas from the swipe file
Give 10 ideas in a table: Hook | Format | Lever | Swipe-file source | Why it fits our audience. Mark the top 3 and turn them into scripts with /ig-reel.

## Score mode (a draft is given)
Score hook, retention, share trigger, save trigger and CTA from 1 to 10. Run `python ig/write.py hook "<hook>"`, name the single biggest fix, and rewrite the hook 3 ways. Be honest: nothing guarantees virality.
