---
name: ig-comment
description: Write comments to leave on other accounts' Instagram posts for niche engagement, or a first comment on the user's own post. Use when the user wants comments for posts, engagement comments, or a first comment.
---
# Comments

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

**On other accounts' posts** (accounts from /ig-plan, or any post the user shares as text, a screenshot or a description): write 3 options per post. Each one is specific to that post, adds a real thought, experience or question, and is 1-2 sentences. No "great post!", no pitch, no links. Use RevGrit Pro's point of view (CRM, follow-up, automation) when it fits naturally. The user posts these by hand, because Instagram's API cannot comment on other accounts' posts.

**First comment on the user's own post:** find the media id with `python ig/ig.py media 5`, draft the comment (extra context or a discussion question), apply the /ig-human rules, show it, and only after the user says yes run:
`python ig/ig.py comment <media_id> "text"`
