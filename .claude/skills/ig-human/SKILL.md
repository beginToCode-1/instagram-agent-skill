---
name: ig-human
description: Make a draft sound like a person wrote it - strips em dashes, stock AI phrases and invisible watermark characters, then rewrites in the brand voice. Use when the user says humanize, make it sound human or less AI, or before any caption, reply or DM goes out.
---
# Humanize

Read `ig/brand.md` for the voice (RevGrit Pro writes plainly, specifically and without hype, in British spelling: "organise", "enquiry").

1. Save the draft to `ig/draft.txt` and run `python ig/write.py clean ig/draft.txt`. It removes invisible watermark characters (zero-width and bidi marks, soft hyphens, odd spaces), changes em and en dashes to commas or hyphens, and lists AI phrases with their line numbers.
2. Read the cleaned file and rewrite by hand:
   - Every flagged phrase (delve, unlock, elevate, seamless, leverage, "in today's fast-paced", "it's not just X, it's Y", "let's dive in", etc.).
   - Any comma the dash swap made clumsy: use a full stop or rephrase instead.
   - Triplets everywhere, perfectly parallel sentences, every sentence the same length.
   - Emoji at the start of every line, and 🚀✨🔥 spam.
   - Hedging and filler, and generic closing questions unless they are the CTA.
3. Add: contractions, specific details, varied sentence length, the odd fragment, plain words, a real opinion.
4. Run `python ig/write.py clean ig/draft.txt` again and confirm that nothing invisible and no flags remain.

Keep the meaning and roughly the same length. Output only the final text unless the user asks for notes.
