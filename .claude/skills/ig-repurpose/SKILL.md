---
name: ig-repurpose
description: Turn one video, podcast, newsletter, blog post or old post into a week of Instagram posts (reels, carousels, quote card, stories, captions). Use when the user wants to repurpose, recycle or convert content for Instagram.
---
# Repurpose into a week of posts

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

**Source:** pasted text, a file, a URL (fetch the page), an old post (`python ig/ig.py media 25`), or a transcript. For a video or podcast, ask for the transcript (YouTube: "... more" -> "Show transcript"). Don't guess what was said.

1. Pull out the 3-5 strongest ideas, with a quotable line for each. Drop the rest.
2. Build the week. Each piece must stand alone, with no "as I said in my video":

| Day | Format | Idea | Built with |
|---|---|---|---|
| Mon | Reel | strongest idea | /ig-reel |
| Tue | Carousel | the how-to | /ig-carousel (rendered slides) |
| Wed | Stories | poll or question on the topic | /ig-story |
| Thu | Reel | contrarian or myth angle | /ig-reel |
| Fri | Quote card | best line | /ig-carousel, 1 slide, publish as image |
| Sat | Carousel | checklist or recap | /ig-carousel |
| Sun | Stories | behind the scenes and CTA | /ig-story |

3. Write every piece in full (scripts, slide copy, captions through the /ig-caption checks). Render the carousels and the quote card.
4. Offer to queue them with /ig-publish. Reels without video yet become drafts.

If the user wants fewer pieces, make only those.
