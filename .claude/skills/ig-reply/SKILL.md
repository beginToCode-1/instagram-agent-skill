---
name: ig-reply
description: Find unanswered comments on the user's Instagram posts, write on-brand replies and post them after approval; hide obvious spam. Use when the user wants to reply to comments or manage comments. The argument "auto" posts safe replies without asking.
---
# Reply to comments

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

1. Run `python ig/ig.py comments 10` to get unanswered comments on the last 10 posts.
2. Draft a reply to each one:
   - Respond to what they actually said, in 1-2 sentences. Answer questions directly.
   - Ask a follow-up question when it's natural, so the thread keeps going.
   - Don't send the same "Thanks!" to everyone. Apply the /ig-human rules (no em dashes, no AI phrases).
   - Never invent prices, timelines, availability or results. Mark those **NEEDS YOU** and suggest "DM us" or the contact page.
   - Comments matching a keyword in `ig/automations.json` are answered by the automation. Skip them.
3. Spam, bots and scams ("DM @x for promo", crypto, fake collabs) don't get replies. Hide them with `python ig/ig.py hide <comment_id>` (reversible with `--unhide`). Never hide genuine criticism. Draft a calm reply or mark it NEEDS YOU.
4. Show a table: @user | Comment | Draft reply / action. **Post nothing until the user says yes** (they can edit first). Then run:
   `python ig/ig.py reply <comment_id> "text"`

**auto mode** (argument "auto", used from /loop or a scheduled task the user set up): post the safe replies and hide clear spam without asking. Leave everything marked NEEDS YOU or criticism untouched. End with a summary: replied / hidden / left for the user.
