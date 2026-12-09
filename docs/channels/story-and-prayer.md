# Story & Prayer

`@StoryAndPrayerDaily` · `UC66uwKFxDZX6iSTHucYW0QQ` · slug `nine-dollar-popcorn` (historical) ·
English only (American English). Line: **"A story from Scripture. A prayer for today."**

The channel of the `storyandprayer.com` product: one Bible story and one prayer per video. The
owner converted it from Nine Dollar Popcorn on 2026-12-07; the name, handle, description,
picture, banner and watermark were replaced that day.

## Status

- **No public video.** Its one earlier upload, the pricing video `STP5N04RJI8`, is private and
  stays private. Never upload a pricing video here; `scripts/nine_dollar_popcorn/upload_run.py`
  refuses to run.
- **The pilot format is approved and episode 1 is scheduled.** The owner approved the format on
  2026-12-07 and asked for *Hannah*, day one of The Waiting Season, to be scheduled with its Short:
  the episode is `DQIXNkrC_qE` (2026-12-07 21:00 Cuiaba, moved up from 12-09 at the owner's request)
  and the Short `IvFkkgcpEzI` (2026-12-08 12:00 Cuiaba). Both follow the [Story and Prayer format](../STORY-AND-PRAYER-FORMAT.md) and the
  [episode pipeline](story-and-prayer-pipeline.md). Further episodes are produced through that
  pipeline when `distribute` allocates them (owner decision 2026-12-09: "distribui" covers all
  channels) or when the owner asks directly, and uploaded only through the pipeline's own
  packager/upload steps.
  `batch` and `run` refuse the channel (never a still image as the long video); `distribute`
  includes it in the audit/allocation and logs the episode-pipeline command, and
  `distribute-shorts` skips it (Shorts are cut from the long videos).
- **Upload profile:** `infinite`, shared with Infinite Random Worlds. Switch the brand channel,
  never sign out.
- **The site is live, so every description and a pinned comment carry the link.** The owner
  registered `storyandprayer.com` on 2026-12-07 (Cloudflare); the site, the free 7-day journal, the
  40-day book and the monthly membership are in the private repository
  `AlexandreZanata/storyandprayer` (sibling folder `../storyandprayer`, its README has the state).
  The rule, the link format and the commands are in the
  [landing-page call to action](../SITE-CTA.md); this channel's own packager already writes the
  story-page link and the pinned comment, which that rule respects.
- **Channel description** (Studio, Customization, Profile): the owner's three paragraphs, then one
  line that sends to `https://storyandprayer.com/start/?src=yt-sap-about` (the free 7-day journal
  and the monthly devotional). Added 2026-12-07 at the owner's request after verifying the channel
  ID; the profile Links field is a separate channel setting and was not touched.
- **The slug is historical.** `nine-dollar-popcorn` remains the registry key and the private
  folder name until the channel has its own kit; then it moves to `story-and-prayer`.
- YouTube allows two name changes and two handle changes in 14 days. One of each was used on
  2026-12-07. `@storyandprayer` and `@storyprayer` belong to other channels.

## Positioning

- **Audience:** United States Christians, mostly 45 and older, the same people Whispers From
  Heaven and the word of reflection speak to.
- **Promise:** a quiet place to bring a heavy heart to God: one person from Scripture in one
  hard moment, told slowly, closed with a prayer to pray along with.
- **Tone:** reverent, tender, biblically grounded. Never prosperity gospel, fear, urgency or a
  promise of an outcome. Never a claim that a person or a team reads or prays over comments.
- **Scripture is never invented.** Quotations are King James Version only, fetched and proved
  verbatim by `scripts/story_and_prayer/scripture.py`; the site's days pass the same kind of check.

## Schedule profile

Audience: United States Christians, mostly 45 and older, who bring a heavy heart to God in the
evening. Evening prayer and devotional listening peaks between 8 p.m. and 10 p.m. local time,
and the shared 2026 engagement guidance is to publish one to two hours before the audience peak.
Cuiaba is one hour ahead of US Eastern time in December.

| Slot (America/Cuiaba) | US Eastern | Kind | Why |
| --- | --- | --- | --- |
| 21:00 | 20:00 | Long video, every two days | Public one to two hours before the 8 p.m. to 10 p.m. prayer window, so the story is indexed when people sit down to pray |
| 12:00 | 11:00 | Short | Late-morning break, the quiet daytime peak for short devotionals; it never competes with the evening long video |

- The registry keeps `slots=(21,)` and `interval_days=2`; Shorts are cut from the long videos and
  are never auto-distributed (see [Shorts](../SHORTS.md)).
- A Short goes public only after the long video it links is public, because Studio's Related video
  field accepts a published long video only. Once the long video is public, link the Short's
  Related video and pin the comments (see the [pipeline](story-and-prayer-pipeline.md), step 12).
- Tuning the hour never changes the frequency. `python3 -m tools.ytbot reschedule --channel
  nine-dollar-popcorn` moves already-scheduled future videos to the current slots, and a Short does
  not sit on a channel slot: while a Short is scheduled at 12:00, move videos with
  `upload_run.py RUN --slot ...` instead, which moves one video and verifies it in Studio.

### Pilot calendar (America/Cuiaba, owner decision 2026-12-07)

| When | What |
| --- | --- |
| 2026-12-07 21:00 (20:00 ET) | Episode 1, *Hannah*, goes public (`DQIXNkrC_qE`) |
| 2026-12-07 21:20 | `follow_up.py`: Short's Related video linked, episode comment pinned |
| 2026-12-08 12:00 (11:00 ET) | Hannah Short goes public (`IvFkkgcpEzI`) |
| 2026-12-08 12:20 | `follow_up.py`: Short comment pinned |
| From 2026-12-09, every two days at 21:00 | Later episodes, each with its Short the next day at 12:00, only when the owner asks for them |

## Visual identity: Lamplight

The lock is `tools/ytbot/prompts/story_and_prayer/identity.txt`. One idea: a single warm light in
a quiet night.

| Role | Colour |
| --- | --- |
| Night Blue | `#101E3C` |
| Indigo Ink | `#0A1326` |
| Lamp Gold | `#E2AE4A` |
| Candle Glow | `#F6DFA4` |
| Vellum | `#F4ECDA` |

- **Style:** flat gouache and cut-paper illustration with a soft paper grain; a night-blue world
  with exactly one lamp-gold light source per image; biblical-era setting.
- **Emblem, "The Lamp and the Page":** an open book whose pages rise like two open hands, with
  one flame above its centre. Lamp gold on night blue.
- **Type:** P052 Roman (a Palatino design) for the name and titles; small tracked capitals in
  Lamp Gold for labels. Every word is drawn by code, never by an image model.
- **It must not look like its sister channels:** no brown engraving or stippling (Whispers From
  Heaven) and no golden-hour photography (the word of reflection).

## Channel art

Private, reproducible state in `.local/ytbot/branding/story-and-prayer/`:

```bash
PYTHONPATH=. python3 .local/ytbot/branding/story-and-prayer/generate.py icon banner  # Codex image tool
python3 .local/ytbot/branding/story-and-prayer/build.py                              # final files
```

| File | Size | Use |
| --- | --- | --- |
| `source-icon.png`, `source-banner.png` | as generated | The approved masters. Never regenerated silently |
| `logo.png` | 800x800 | Channel picture |
| `watermark.png` | 512x512, transparent | Video watermark, shown for the whole video |
| `banner.png` | 2560x1440 | Banner; the name sits inside the 1546x423 area every device shows |
| `mark.png` | transparent | The emblem alone, for videos and pages |
| `board.png` | 2000x1500 | Review sheet |

They are applied in Studio under Customization, Profile. The emblem and the landscape were made
by the image tool; the name and the line on the banner are drawn by `build.py`.

## Prompts

`tools/ytbot/prompts/story_and_prayer/`: `identity.txt` (the visual lock), `thumbnail.txt`,
`shorts_background.txt`, `article_header.txt`, `metadata.txt`, `topics.txt` and `shorts.txt`.

- The script prompt needs a **Scripture ledger** after the theme and answers
  `SCRIPTURE LEDGER REQUIRED` without one, so a script is never written from memory.
- Titles are "Name: the human situation", at most 70 characters.
- The metadata prompt carries no link and no call to action; code adds the link and the pinned
  comment (`tools/ytbot/site_cta.py`).
- A Short is one moment of one story plus a two or three sentence prayer, 35 to 55 seconds.

## Kit

`scripts/story_and_prayer/` (tests in `tests/test_story_and_prayer_kit.py`) holds the Scripture
ledger and checker, the episode validator, the Codex scene art with contact sheets and shot boxes,
the stills renderer (camera moves, dissolves, code-drawn verse and prayer lines, end card) and the
packager (subtitles, chapters, description, pinned comment) and the vertical Short renderer.
The exact commands are in the [episode pipeline](story-and-prayer-pipeline.md).
Narration is local ZONOS3-Mini (Thaddeus, English profile) in one pass via
`narrate_chatgpt.py` (file name historical) since the owner's 2026-12-09 decision that replaced
ChatGPT/Gemini web audio on every channel; see [ZONOS narration](../ZONOS-NARRATION.md). The
storyboard kit's sentence-by-sentence Gemini narrator (`scripts/nine_dollar_popcorn/narrate_gemini.py`)
remains reference material only and is not mixed into episodes.

## Not built yet

- Everything listed under "Not built yet" in the
  [Story and Prayer format](../STORY-AND-PRAYER-FORMAT.md).
- The move from the historical slug to `story-and-prayer` in the registry, tests and desktop
  catalog.
