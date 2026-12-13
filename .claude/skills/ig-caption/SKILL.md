---
name: ig-caption
description: Write an Instagram caption and check the text visible before "... more", length, hashtags and AI tells. Use when the user needs a caption for a post, reel or carousel.
---
# Caption

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

Rules:
- Line 1 is the hook and must work alone. Only about 125 characters (or 2 lines) show before "... more".
- Put the main keyword in the first sentence. Instagram search reads captions.
- Short lines and white space. 1-3 lines for punchy reels, 100-300 words for teaching or a story.
- One CTA: save, send to a teammate, "comment KEYWORD" (when a DM automation exists), or the link in bio.
- 3-5 specific hashtags at the end. Instagram allows 5, and the tools reject more.
- Never invent results, prices or client names.

Process:
1. Write the caption to `ig/caption.txt`.
2. `python ig/write.py clean ig/caption.txt` strips invisible watermark characters and em dashes, and flags AI phrases. Rewrite anything it flags.
3. `python ig/write.py check ig/caption.txt`. Fix every item in `issues`.
4. Show the user the final caption and quote the **visible before "... more"** text exactly as the check returned it.

Also give **alt text** (one sentence describing the visual). The API can't set alt text, so the user adds it in the app (Edit -> Alt text) after posting.
