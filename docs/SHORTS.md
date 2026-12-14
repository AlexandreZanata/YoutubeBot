# Shorts protocol

Vertical Shorts use a separate, faster path from the long-form batch. Every channel publishes
them, always with one generated background image and burned-in subtitles.

## Format

| Field | Value |
| --- | --- |
| Canvas | 1080x1920, 9:16 |
| Duration | about 35 to 55 seconds |
| Script | 90 to 130 Brazilian Portuguese words |
| Background | one generated 1080x1920 image per Short, in the channel art style |
| Audio | ChatGPT Read aloud, Cove voice |
| Subtitles | centered, large condensed sans, burned in |
| Thumbnail | none; the generated image is the video background |
| Related video | one different, already-published long video of the same channel |
| End screen | not applied |
| Upload | Zaflas upload-only profile |
| Generation | legacy profile with ChatGPT and audio capture |
| Schedule | 2 per day at 09:00 and 18:00 America/Cuiaba |
| Media | `.local/ytbot/channels/zaflas/shorts/` (symlink to `/data/zaflas-shorts`) |

The long-form Zaflas videos remain one per day at 11:00 America/Cuiaba (12:00 in
Sao Paulo/Brasilia). Shorts are separate uploads and keep their own hours.

The 35-to-55-second duration is a target. A Short that comes out longer is accepted and
published without being re-rendered.

## Related video link

Every Short links to a different long video already published on the same channel. The link is
set in Studio's **Related video** field after the Short is scheduled, never points to another
Short and never points to an unpublished draft. The linker rotates through the channel's public,
processed videos so two Shorts in the same batch do not reuse the same target.

## One image per Short

Every Short generates its own 1080x1920 image from that story's subject and place. Never reuse
a background, character or composition from another Short. The image request leads with the
topic and asks for a scene specific to it. After generation, the bot checks each image's
16×16 brightness signature against the channel's other Shorts. The bot keeps the old attempt
and generates a different scene once when fewer than 24 brightness bits and fewer than 96
horizontal edge bits differ.

Zaflas is the only Portuguese channel. A short script that comes back in English is rejected
and rewritten once; a second English result fails the asset before audio, render or upload.

## Channels with Shorts

Every channel now publishes Shorts. Each one keeps its own generated art style, topic queue
and slot hours, and no Short receives a custom thumbnail:

| Channel | Protocol | Cadence |
| --- | --- | --- |
| Zaflas | `faith-shorts` | 2 per day at 09:00/18:00 |
| the word of reflection | `faith-shorts`, Paper Diorama only (`paper_shorts`; locked rule 2026-12-14) | 4 per day at 08:00/12:00/17:00/21:00 |
| Whispers From Heaven | `faith-shorts` | 2 per day at 09:00/21:00 |
| zanata | `faith-shorts` | 1 per day at 09:00 |
| fallem prince | `faith-shorts` | 1 per day at 21:00 |
| Infinite Random Worlds | `faith-shorts` | 1 per day at 09:00 |
| Vocal Pages | `faith-shorts` | 1 per day at 21:00 |
| Midnight Tales | `faith-shorts` | 1 every 2 days at 09:00 |
| Sepia Atlas | `faith-shorts` | 1 every 2 days at 09:00 |
| Bathylora | `faith-shorts` | 1 every 2 days at 21:00 |
| Story & Prayer (slug `story-and-prayer`) | cut from the long video once its format is in production; `faith-shorts` only when called explicitly | 1 per day at 12:00, skipped by `distribute-shorts` |

### Reflection Shorts are always Paper Diorama

Since 2026-12-14 the word of reflection makes its Shorts only with the Paper Diorama library (`tools/paper_film`),
the library of the Whispers From Heaven Shorts, never with the procedural stained-glass mosaic or a still image
(owner rule, never to be changed). `faith_shorts.PAPER_ONLY_CHANNELS` routes the channel to
`tools/ytbot/paper_shorts.py`, which builds each Short from a written spec in
`tools/ytbot/paper_specs/reflection.py`. Write more specs when `distribute-shorts` reports that Reflection has no
capacity left. A Short whose upload was interrupted is never uploaded twice: the next run only finishes its
scheduling and, when the draft has no Related video yet, links one no other Short uses and records it in
`upload.json`. See [the channel profile](channels/the-word-of-reflection.md).

## Intelligent Shorts distribution

```bash
python3 -m tools.ytbot distribute-shorts --count 10
python3 -m tools.ytbot distribute-shorts --count 10 --dry-run
python3 -m tools.ytbot distribute-shorts --count 10 --skip-comment-replies
```

The distributor compares the last future slot confirmed for each channel and gives the next
Short to the earliest-ending queue. It advances that queue using the channel's Short hours
and cadence, and skips channels whose unused topic lists are exhausted. Each channel keeps
its protocol, language and style. A topic with an existing run marker is left for explicit
reconciliation so a missing upload acknowledgement cannot trigger a duplicate.

`--skip-comment-replies` starts Shorts production without opening the Studio inboxes.
Shorts share the generation slots with long-form jobs and acquire the upload profile and
channel locks before starting Chrome. Finishing a Shorts run leaves the shared generation
browser available to other jobs.

## Command

```bash
python3 -m tools.ytbot shorts --channel zaflas --count 12 --per-day 2
```

Optional: `--start-date YYYY-MM-DD`, `--skip-slots N` (leave the first N schedule slots to
another run), `--start-index N`, `--upload-account zaflas`.

## Fast protocol

Each short runs through four stages and logs its own duration:

1. **Script** (`script Ns`): one ChatGPT message with `prompts/zaflas_agro/shorts.txt`,
   90 to 130 Portuguese words, rejected outside 60 to 180 words.
2. **Audio** (`audio Ns`): Read aloud through the capture extension, saved as
   `narration.aac`.
3. **Thumbnail** (`thumbnail Ns`): Codex renders one vertical 9:16 image with
   `prompts/zaflas_agro/thumbnail-shorts.txt` and saves `thumbnail.png` at **1080x1920**.
   The title sits in the upper half in ultra condensed uppercase with one or two yellow or
   green accent words, and the lower half carries one photoreal farm detail. Never crop a
   16:9 design for a short: the phone frame would cut the text.
4. **Render** (`render Ns`): one pass at 1080x1920, 30 fps, portrait background, burned-in
   subtitles, no music and no end screen.
5. **Upload** (`upload Ns`): the proven long-form path with a custom thumbnail and no end
   screen. The title, description, thumbnail and schedule are applied through the edit page,
   and the video id is resolved by the unique title when the Studio share link stays in
   `Criando o link...`. The dialog-only schedule was abandoned: Studio can close the upload
   wizard before saving, which loses the draft.

A short should take about three to four minutes end to end.

For new `faith-shorts` batches, the next Short's assets can run while Studio checks,
schedules and links the previous Short. A single Studio worker holds the channel's
upload-profile lease throughout the batch. It completes each upload and Related video
step before accepting the next Short. An unconfirmed upload is recorded once, while a
confirmed expired session opens the bound account's login and stops that channel.

The upload file is staged in `.local/ytbot/upload-tmp/` before Studio reads it. Studio
reports `Arquivo ilegível` when the file is hard-linked inside the `/data` symlink, so never
hand Studio a path under `channels/zaflas/shorts` directly.

## Failure handling

- `Arquivo ilegível` aborts the upload; do not retry the same staged path.
- If the dialog closes before `Envio concluído`, the upload is unconfirmed; check the Studio
  content list before sending the file again.
- A short with a recorded `upload.json` video ID is never uploaded twice; schedule the draft.
- Record failures and continue with the next topic.

## Optional AI Video Mode (Shorts Only)

Shorts optionally support `--visual-mode ai-video` using Google Flow (`google-flow`),
manual clip import (`manual-import`), or explicitly approved paid Gemini Video API
(`gemini-api`), while keeping `--visual-mode static` as the default. Long-form pipelines
never use AI video clips. See [Google Flow Shorts](GOOGLE-FLOW-SHORTS.md).


## Gemini engine

Shorts are generated with Gemini (owner approval 2026-11-26). The script, the vertical
background image and the read-aloud narration all come from the signed-in Gemini session in
the Google Flow browser profile (`https://gemini.google.com/app`, CDP port 9345). No API key
is used. Narration uses the approved Gemini read-aloud voice and is routed from the Flow
Chrome process or its audio-service child to an isolated PulseAudio monitor. The capture
trims leading and trailing silence and encodes AAC at the original playback speed.
The local renderer burns the subtitles and assembles the 1080x1920 video. To select Gemini,
use `faith-shorts --engine gemini`. `distribute-shorts` uses it by default. `--engine chatgpt`
selects ChatGPT. Long videos
keep ChatGPT: the Gemini web app refuses long read-aloud texts (tested with 576 and 2,000
words), so it cannot narrate a 60+ minute episode. The approved Gemini read-aloud voice is
fixed. Both engines apply the channel narration and background prompts. The bot validates
the script's language and length before narration, verifies the Gemini read-aloud text, and
checks each generated background for similarity before rendering. A near-duplicate is
replaced once. If Gemini fails, generation falls back to ChatGPT web. A confirmed missing
browser or composer bypasses Gemini for the rest of that channel batch, and an unavailable
audio stream or silent capture bypasses Gemini narration while leaving its image stage
available. The next channel batch checks Gemini again.

ChatGPT web is the standing default when Gemini misbehaves (owner decision 2026-12-07). A Gemini
stage (script plus read-aloud, or the background image) counts as failed when it raises. Two failed
stages in a row, or a single stage slower than 420 seconds, pause Gemini for 3,600 seconds: every
Short in every process then goes straight to ChatGPT web for the script, the background and the
narration, and the log says `Gemini paused for N more minute(s)`. One good stage clears the failure
count, and Gemini is tried again after the pause. The counters live in the private
`.local/ytbot/gemini-fallback.json`; delete the file to resume Gemini early. The policy is in
`tools/ytbot/engine_fallback.py` and covered by `tests/test_engine_fallback.py`.

The first Gemini operation can start hidden Chrome for an existing dedicated Flow
profile. A matching browser is reused in either mode, and a profile already open
without its debug port stays open. If a profile is missing, busy, or unavailable,
the batch uses ChatGPT web. Google sign-in or a challenge still requires the owner.
