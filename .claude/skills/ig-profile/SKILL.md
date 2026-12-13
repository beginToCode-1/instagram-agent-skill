---
name: ig-profile
description: Score an Instagram profile out of 100 and rewrite the weak parts (name field, bio, link, highlights, pinned posts), and keep the shared brand file up to date. Use when the user wants a bio, a profile review, score or optimization, or to set their niche and voice.
---
# Profile score /100

1. Run `python ig/ig.py me` and `python ig/ig.py media 30`. If it isn't connected, ask for a screenshot of the profile.
2. Read `ig/brand.md`. Ask the user what the API can't show: highlights (names and covers), what's pinned, and whether the profile picture is a clear logo or face.
3. Score each line and give one reason:

| Area | Points | Full marks when |
|---|---|---|
| Name field | 10 | It holds a searchable keyword, e.g. "RevGrit Pro · CRM & AI Automation" (max 64 chars) |
| Handle | 5 | Short, matches the brand, no random numbers or underscores |
| Bio: who it's for | 15 | It names the audience (service businesses) |
| Bio: what you get | 15 | It names the outcome, not just the service list |
| Bio: proof | 10 | A real number, client type or credential |
| Bio: CTA | 10 | It tells people exactly what to do next |
| Link | 10 | One clear destination that matches the CTA |
| Profile picture | 5 | Logo or face, readable at a tiny size |
| Highlights | 10 | 4-6 with clear names (Services, Results, Process, FAQ, About) |
| Consistency | 10 | Posted at least 3 times a week over the last 30 days (from the media timestamps) |

4. Rewrite everything that scored under full marks: 3 bio options (max 150 chars each, count them), the name field, link plan, highlights, and 3 posts to pin. Apply the /ig-human rules. No invented proof: use `[real result]` if needed.
5. Update `ig/brand.md` with anything the user confirmed, and remove those TODO markers.

The API can't edit the profile, so the user pastes the changes in the app.
