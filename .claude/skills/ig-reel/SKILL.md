---
name: ig-reel
description: Turn an idea into an Instagram Reel script - three hooks from 26 formulas, scored, then on-screen text, a timed beat sheet, cover text and caption. Use when the user wants a reel, short-form video or video script for Instagram.
---
# Reel script

Read `ig/brand.md` first: RevGrit Pro's audience, offer and voice. Lines marked TODO are unconfirmed, so never invent them (handle, client results, prices). Ask, or leave a `[placeholder]`.

1. Get the topic and goal (reach, leads, trust). Ask once if either is missing. Default length 20-35s.
2. Read [hooks.md](hooks.md). Write **3 hooks from 3 different formulas** that fit the topic.
3. Score them: `python ig/write.py hook "hook 1" "hook 2" "hook 3"`. The scorer is good at catching weak hooks (greetings, vague words, too long) but is only a little better than a coin flip at picking the winner, and you should say so. Fix anything under 60, then pick using your own judgement plus the score, and say why.
4. Write the reel:
   - 0-1.5s: the hook lands three ways at once: what's on screen, the on-screen text, and the spoken line.
   - One idea only. Change something every 2-3s (cut, angle, zoom, new text).
   - Most people watch muted, so on-screen text carries the story, max ~7 words per beat.
   - Deliver the payoff before the last 3 seconds. Loop the last line back into the hook when you can (it drives rewatches).
   - CTA tied to the value: save, send to a teammate, or "comment KEYWORD" when a DM automation exists (see /ig-dm).
5. For animated how-to reels, use the retention structure:
   - **Hook = the whole promise in one line** ("How to get X, Y and Z, while you're ..."), with the full system already moving on screen in frame 1. The first caption is readable on the first frame.
   - **Show the plan by second 6-10** as a short checklist, with the last step blurred. Say "stay for the last one" and why it matters. That step must then deliver.
   - **One world.** Everything happens in the same machine, app or inbox. Move the camera around it instead of cutting to unrelated slides.
   - **The screen acts out each word.** A message arrives when it's said, a timer starts when it's said. No empty panels, no still frames.
   - **Captions on top**, spoken words dim, at most one highlighted word per caption (numbers and money first).
   - **"You could stop here. Don't."** just before the last step, then reveal it.
   - **Close the loop:** the last step feeds step one, back in the wide shot. Then the comment keyword, shown as a real comment and the reply people actually get.
   Copy the structure of a reference reel, never its characters, footage or wording.
6. Never invent client results or numbers. Use a `[real number]` placeholder and flag it.

## Output
**Hooks**: the 3 options with formula name and score, winner marked.

**Beat sheet**
| Time | Shot / what's on screen | On-screen text | Voiceover |
|---|---|---|---|

**Cover text** (max 5 words, readable as a grid thumbnail) · **Audio** (original voiceover, or the kind of sound that fits; the API can't attach music or choose the cover frame, so the user does that in the app) · **Caption** (the /ig-caption process).

Then offer /ig-publish once the video file exists.
