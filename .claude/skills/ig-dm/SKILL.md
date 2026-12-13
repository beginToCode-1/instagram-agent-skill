---
name: ig-dm
description: Read the Instagram DM inbox, write replies that answer and qualify leads, send after approval, and set up comment-to-DM keyword automations. Use for DMs, messages, inbox, lead follow-up, DM templates, or "comment X and we'll DM you" automations.
---
# DMs

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

Instagram's rules, which the API enforces: you can only message people who messaged you first, within 24 hours of their last message. Private replies to a comment are allowed within 7 days of the comment. No cold or mass DMs: they are blocked and put the account at risk.

## Inbox
1. Run `python ig/ig.py dms` to get recent conversations.
2. For each conversation where the last message is theirs and is under 24 hours old, draft a reply that:
   - answers their question,
   - qualifies with one question at a time (what they use now, team size, what's breaking, timing),
   - moves to one next step: a call or https://revgritpro.com/contact/.
   Apply the /ig-human rules. Never invent prices, timelines or results. Mark those **NEEDS YOU**.
3. Show the drafts and send each one only after the user says yes: `python ig/ig.py dm <user_id> "text"` (the user id is the other participant's `id`, from `from.id` on their messages).

**auto mode** (argument "auto"): send only replies that use facts already in `ig/brand.md`. Anything else gets a holding reply ("Good question, I'll get [name] to answer this properly today") and is marked NEEDS YOU in the summary.

## Comment-to-DM automations
Rules live in `ig/automations.json` (example: `ig/automations.example.json`):
```json
[{"keyword": "CRM", "dm": "Here's the checklist: https://...", "reply": ["Sent, check your DMs", "Just sent it over"]}]
```
- `keyword`: a whole word, any case. `reply`: a public reply (pick one at random from the list). Optional `media_id` limits the rule to one post.
- `python ig/ig.py tick` (scheduled every 5 minutes, see README) checks the last 10 posts. A matching comment gets the DM plus the public reply. Each comment fires **once only**, and only within 7 days.
- When adding a rule: write the DM and replies with the user, confirm, then write the file. Tell them to put "Comment KEYWORD" in the caption.

## Templates on request
Welcome message, lead qualification, follow-up after a call, the keyword DM. Keep them short and conversational, one question per message.
