---
name: ig-carousel
description: Write an Instagram carousel cover and slide copy, then build the 1080x1350 slides as JPEGs in the RevGrit Pro style. Use when the user wants a carousel, slides, a swipe post or a quote card.
---
# Carousel

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

## 1. Copy
- 6-10 slides usually (max 20).
- Cover: a hook of max 10 words plus a one-line promise. It must work as a grid thumbnail, so use a /ig-reel hooks.md formula.
- Slide 2: the stakes, a second hook for people who swipe.
- Middle: one point per slide. Title max ~8 words, body max ~35 words. Use concrete examples, and "- " lines for bullets.
- Second to last: a recap (this is what makes people save it). Last slide: one CTA.
- No emoji or arrow symbols: the brand font can't draw them, and the renderer strips them and reports a warning.
- Never invent numbers or client results.

Show the copy as a table (Slide | Title | Body) and get a yes before rendering.

## 2. Render
Write `ig/out/<short-slug>.json`:
```json
{"handle": "@<handle from brand.md>", "slides": [
  {"title": "Cover hook", "body": "One-line promise"},
  {"title": "1. Point", "body": "Intro line\n- bullet\n- bullet"},
  {"title": "CTA slide", "body": "Comment CRM and we'll send the checklist", "theme": "brand"}
]}
```
Themes: `dark` (default, ink background), `light` (mint), `brand` (teal, the default for the last slide).

Run `python ig/carousel.py ig/out/<short-slug>.json`. It writes `ig/out/<short-slug>/01.jpg`... **Open and look at every slide** (read the JPGs). Fix any crowded, cut-off or empty-looking slide and render again. If `warnings` isn't empty, fix the copy.

## 3. Caption and publish
Write the caption with /ig-caption. Then /ig-publish with type carousel and the slide files, comma-separated in order. Local files upload automatically.

A single slide makes a quote card: publish it as type image.
