# the word of reflection channel profile

## Identity

| Field | Value |
| --- | --- |
| Channel | the word of reflection |
| Handle | `@thewordofreflection` |
| Channel ID | `UCISw6UDaFINPRuuMr0s7tpA` |
| Language | English only |
| Cadence | two videos per day at 08:00 and 21:00 America/Cuiaba |
| Upload account | `reflection` (upload-only profile, same Google account as Vocal Pages) |
| Generation account | `legacy` |
| Background | Whispers brown stippling loop |

The channel shares the Google account with Vocal Pages. Switch the brand channel in Studio;
never sign out of the Google account and never copy another browser profile.

## Schedule profile

Audience: the same United States Christian viewers as Whispers From Heaven, concentrated in
US Eastern and Central time. Biblical story videos serve the morning devotional and the
evening reflection windows. Cuiaba is one hour ahead of US Eastern time in November.

| Slot (America/Cuiaba) | US Eastern | Why |
| --- | --- | --- |
| 08:00 | 07:00 | Morning devotional, 1 to 2 hours before the religious-niche 9 a.m. to 12 p.m. EST peak seen in 2026 posting data |
| 21:00 | 20:00 | Evening reflection window (7 to 9 p.m. local) before sleep |

The two slots are 13 hours apart and the daily count stays two. Before 2026-11-20 the channel
published at 05:00 and 17:00 America/Cuiaba (04:00/16:00 US Eastern), hours that miss both
devotional peaks.

**Shorts (owner decisions 2026-12-09 and 2026-12-14):** four Shorts per day at 08:00, 12:00, 17:00 and
21:00 America/Cuiaba. **Locked rule (2026-12-14, never to be changed): every Reflection Short is a Paper
Diorama film made with the same library as the Whispers From Heaven Shorts (`tools/paper_film`): layered
cut-paper sets, a multiplane camera, ZONOS narration, music and ambience computed by the library.** The
procedural `illuminated_glass` stained-glass mosaic with its generic animation (a scroll, a lamp, a gate, a
sun over a grid of coloured panes) and the still-image Short are not used on this channel any more; the
2026-12-09 interleave of procedural and static Shorts no longer applies to Reflection (it still does for
Whispers and Story & Prayer). Shorts made before 2026-12-14 in those formats stay as they are.

How a Reflection Short is made: one spec per Short in `tools/ytbot/paper_specs/reflection.py` (title,
reference, eight paragraphs that follow the passage and close with one reflection, one plan row per
paragraph); `tools/paper_film/shorts_gen.py` writes the project; `tools/ytbot/paper_shorts.py` narrates it
with ZONOS, validates it, renders it with Blender, verifies it (clean decode, cuts on frame, voice within
40 ms), uploads it and schedules it on the next free Shorts slot with a published long video in Related
video. `faith-shorts --channel reflection` and `distribute-shorts` route here automatically; when no spec is
left they stop and ask for more specs (the capacity of Reflection is the number of unscheduled specs).
Follow [the paper film guide](../paper-film/README.md) and [its art direction](../paper-film/ART-DIRECTION.md):
no faces, no on-screen text, no cruelty shown, narration never sped up or cut. See also
[ZONOS narration](../ZONOS-NARRATION.md).

## Catalog snapshot

Measured from the public Videos tab on 17/11/2026:

- **43 videos**
- Shortest **10.9 min**, median **14.8 min**, mean **14.7 min**, longest **19.4 min**
- Two uploads per day at **05:00** and **17:00 America/Cuiaba**

Duration target: **14 to 16 minutes**, about **2,200 to 2,500 words**. The hard cap follows the
longest video plus 30 minutes, so articles up to **48,000 characters** are accepted.

## Subjects

Biblical characters in one concrete moment of fear, waiting, exhaustion or doubt. Titles pair
the name with the human situation:

- *Hannah: When You've Prayed So Long You Have No Words Left*
- *Elijah's Breaking Point: When You've Been Strong for Too Long*
- *Joseph: When God's Promise Feels Far Away*
- *When the Storm Is Louder Than Your Faith, Peter's Walk on Water*
- *The Cave Where David Refused to Force God's Promise*

## Thumbnail formula

Measured from the recent catalog, all 1280x720:

1. Full-bleed cinematic photograph, no side panel and no badge.
2. One biblical figure in an ancient Near-East setting: woven robes, dust, stone, olive trees,
   a doorway or a hillside at golden hour.
3. Emotional, believable face and hands, warm golden light, deep shadows, earth tones.
4. Two or three words in huge white ultra-bold sans, uppercase, stacked, upper left or center:
   *SILENT PRAYER*, *BREAKING POINT*.
5. No outline, glow, logo, watermark, book cover or extra text.

## Pipeline notes

- Same render path as the other channels: 1920x1080, subtitles burned in, five-second quiet
  tail, no music.
- Narration is never sped up.
- The upload profile is upload-only; generation stays in `legacy`.

## Landing page

Every description and a pinned comment carry the `storyandprayer.com` landing-page link since
2026-12-07 (owner decision): see the [landing-page call to action](../SITE-CTA.md).
