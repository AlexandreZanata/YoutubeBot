# fallem prince channel profile

## Identity

| Field | Value |
| --- | --- |
| Channel | fallem prince |
| Handle | `@fallemprince` |
| Channel ID | `UCc288lF54UDCCGhTKIkr7BQ` |
| Language | English only |
| Format | Long-form dark monochrome narrative engravings, psychology of everyday life |
| Cadence | two videos per day at 10:00 and 21:00 America/Cuiaba |
| Upload account | `legacy` (generation and upload share the main profile) |
| Background | Ember Watch day-and-night loop with burned-in English subtitles |

Articles target at least 6,500 words (40,000+ characters). The dense and classic thumbnail
prompts alternate in twelve-video batches; the style files stay in
`tools/ytbot/prompts/fallem_prince/`, and the two style-reference images are never attached.

[Ember Watch](fallem-prince-ember-watch.md) is the default background for new long-form renders.
Install the approved 120-second 1920×1080, 30 fps silent MP4 at
`.local/ytbot/backgrounds/fallem-prince-ember-watch.mp4`. The renderer repeats it to the end of
the existing narration and five-second outro, with the English subtitles timed across the full
video. The private background file is required to render new episodes.

## Shorts

Silver Scratchboard is the selected style for future handcrafted mini-film Shorts. Each film
uses an original story, a sequence of Blender shots, and practical action in portrait framing
with the approved English Gemini Read Aloud voice. The edit is caption-free and targets
35–55 seconds. See the [Silver Scratchboard production guide](fallem-prince-silver-scratchboard.md).

The [pointillism guide](fallem-prince-pointillism.md) covers the standard single-image format.
The [Blender asset library](fallem-prince-blender-library.md) documents the selected style and
the Shadow Theatre and Graphite Miniatures comparison pilots.

Shorts have one daily slot at 21:00 America/Cuiaba, with at least 60 minutes of lead time and
a different already-published long video of this channel in the Related video field for each
Short. See the [Shorts workflow](../SHORTS.md).

## Schedule profile

Audience: United States adults, roughly 25 to 55, who watch contemplative psychology and
philosophy of everyday life. Consumption splits into a late-night reflection window and the
general long-form morning window. Cuiaba is one hour ahead of US Eastern time in November.

| Slot (America/Cuiaba) | US Eastern | US Pacific | Why |
| --- | --- | --- | --- |
| 10:00 | 09:00 | 06:00 | Morning long-form window: 9 a.m. is the strongest weekday slot in Buffer's 2026 study of 1.8M videos, and publishing here also leads the midday browsing peak by 1 to 3 hours |
| 21:00 | 20:00 | 17:00 | Prime-time start of the night-owl window where dark psychology is actually watched (evening peaks 6 to 11 p.m. in 2026 engagement data) |

The two slots are 11 hours apart, the daily count stays two, and scheduling always keeps at
least 60 minutes of lead time. Historical note: before 2026-11-20 the channel published at
00:00/06:00/12:00/18:00 America/Cuiaba; days carrying those legacy extras are rebalanced into
future 10:00/21:00 slots until every day holds at most two videos.
