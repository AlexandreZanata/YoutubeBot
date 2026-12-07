# Story and Prayer: episode pipeline

The exact commands for one long episode of [Story & Prayer](story-and-prayer.md), in order. The
format is [STORY-AND-PRAYER-FORMAT.md](../STORY-AND-PRAYER-FORMAT.md); this page only says what to
run and what must be true before the next step. Every command runs from the repository root.

```bash
RUN=.local/ytbot/channels/nine-dollar-popcorn/story-prayer/<season>/<day>-<person>
KIT=scripts/nine_dollar_popcorn        # build_episode.py and narrate_gemini.py
SP=scripts/story_and_prayer            # this kit
```

The kit needs `skia-python`, `numpy`, `Pillow`, `ffmpeg` and the P052 fonts in
`/usr/share/fonts/opentype/urw-base35/`. OpenCV (`cv2`) is used when installed because it warps
the camera moves about five times faster; without it the renderer falls back to skia alone.

## 1. Ledger

```bash
python3 $SP/scripture.py fetch "1 Samuel 1:10" [--use paraphrased]   # prints one entry
```

Paste the entries into `$RUN/scripture.json` (`{"translation": "KJV", "entries": [...]}`). Responses
are cached in `.local/ytbot/library/story-and-prayer/bible/kjv/` and requests are two seconds apart.
Never type a verse from memory.

Gate: every quoted or retold passage has an entry whose `text` is the API text unchanged.

## 2. Script

Write `$RUN/episode.json` (format section 7 and the producer brief). Then:

```bash
python3 $SP/validate_episode.py $RUN/episode.json
python3 $SP/scripture.py check $RUN
```

Gate: no `FAIL` lines. The validator prints a table per segment; `WARN` lines are budget advice
(10% outside a total, any segment outside its words). `check` proves every quoted span is a verbatim
span of the ledger and that `ref` and `refs` exist.

## 3. Build

```bash
python3 $KIT/build_episode.py $RUN/episode.json
```

Gate: it prints the scene, sentence and word counts and writes `narration.json`, `storyboard.json`
and `article.txt`. Never edit those by hand.

## 4. Narration

ChatGPT web Read aloud is the default narrator (owner decision 2026-12-07): the whole text goes in one
message through the legacy profile (ChatGPT login and the capture extension), Read aloud plays it in
the voice the owner selected (Cove), the extension records it and faster-whisper times every sentence.

```bash
PYTHONPATH=. python3 $SP/narrate_chatgpt.py $RUN/narration.json > $RUN/narrate-chatgpt.log 2>&1   # about 2 minutes
```

Gate: `narration.wav`, `timeline.json` and `narrate-chatgpt.json` exist, coverage is 100% and no
sentence is weak (exit code 0). Exit code 2 prints the weak sentences: read `narration-words.json`
beside them, and record again with `--redo` if ChatGPT dropped or changed words; `--align-only`
repeats the alignment of an existing recording. The paragraph breaks of the message come from the
sentences that ask for a long pause. A robot check or sign-in page stops the run: stop and report.

The alternative, when ChatGPT is unavailable, is Gemini sentence by sentence through two sessions,
which at its measured pace (22 of 188 takes in 90 minutes, most answers an error) needs hours:

```bash
PYTHONPATH=. python3 $KIT/narrate_gemini.py $RUN/narration.json > $RUN/narrate.log 2>&1
```

Run it once in the background and rerun the same command only to fill gaps
([Nine Dollar Popcorn pipeline](nine-dollar-popcorn-pipeline.md), Step 4). Never mix the two voices
inside one video. The Gemini narrator gives up on its own: after six failed sentences
(`--max-failed`), 30 minutes with sentences still waiting (`--budget-minutes`) or a robot check on
every profile, it runs `narrate_chatgpt.py` on the whole script and the Gemini takes stay unused in
`voice/`. `--no-fallback` keeps the old behaviour of staying on Gemini.

## 5. Art, while the narration runs

```bash
python3 $SP/make_art.py make $RUN                 # one image per scene; resumes; never overwrites
python3 $SP/make_art.py sheet $RUN                # art/sheet-<n>.png, six images each, 10x10 grid
```

Open every sheet. Replace a bad image with `make $RUN --redo sc07` (the old file goes to
`art/rejected/`; at most twice per scene). Gate: no letters or marks, one light, the same person
everywhere, the palette held. A Codex usage limit or two empty answers stop the run with the reset
time; nothing else draws images.

## 6. Focus boxes

`sheet` lists the missing boxes. Read them off the grid and write `$RUN/art/focus.json`:

```json
{"sc07": {"face": [0.42, 0.18, 0.61, 0.40], "hands": [0.35, 0.55, 0.58, 0.74]}}
```

Coordinates are 0 to 1 from the top-left of the image. `wide` shots never need a box. Gate:
`render_stills.py validate` reports no missing box.

## 7. Thumbnail

```bash
python3 $SP/make_art.py thumbnail $RUN                      # art/thumbnail.png (episode["thumbnail_art"])
python3 $SP/render_stills.py thumbnail $RUN --words "TWO TO FOUR" --accent WORD
```

The words are drawn by code, never repeat the title, and the PNG must read at 320 pixels wide.
Open it. Gate: legible at 320 px, subject in the right two thirds.

## 8. Render

```bash
python3 $SP/render_stills.py validate $RUN                  # art, boxes, timeline, shots under 25 s
python3 $SP/render_stills.py frame $RUN --at 123.4 --out /tmp/f.png   # look before the long run
python3 $SP/render_stills.py render $RUN [--workers 6]      # video.mp4 + render_manifest.json
```

Gate: `validate` is clean. `render` makes 1920x1080, 30 fps H.264 CRF 18 and AAC 192 kb/s 48 kHz,
with one static narration gain toward -16 LUFS and a true peak under -1.5 dBTP. Check
`render_manifest.json` (duration, `gain_db`, `output_loudness`) and that the duration equals the
timeline plus the hold. Narration is never sped up, pitch-shifted or compressed; the ChatGPT capture, too quiet for a static gain, also gets a transparent peak limiter (`limited` in `render_manifest.json`).

## 9. Package

```bash
python3 $SP/package.py $RUN
```

Needs `episode["description"]` (100 to 180 words). Writes `subtitles.srt`, `metadata.json`,
`description.txt` and `pinned-comment.txt`. Gate: read them; the first chapter is `0:00`, "The
prayer" is its own chapter, no chapter is under 10 seconds, the title is at most 70 characters.

## 10. Check

```bash
ffmpeg -hide_banner -nostats -i $RUN/video.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:"
mkdir -p $RUN/qc && ffmpeg -i $RUN/video.mp4 -vf fps=1/20 $RUN/qc/f-%03d.png
```

Gate: -19 to -15 LUFS, peak below -1 dBFS; open every frame (same person, no letters in images,
readable prayer lines, clean end card). Then stop: nothing is uploaded or scheduled without the
owner's approval, and the first episode stays private.

A stale timeline (`sentences are not in the timeline`) means the narration is older than
`episode.json`: narrate again. Never edit the ledger to fit the script; copy the entry again.

## 11. The Short

The Short is the episode's cold open plus its turn, cut from the episode's own sentences
([format](../STORY-AND-PRAYER-FORMAT.md), section 6), with its own 9:16 picture. It is built
beside the episode in `$RUN/short/` and never uploads or schedules anything.

```bash
# 1. short/narration.json: the chosen sentences of narration.json (a `ref` key on a Scripture quote),
#    narrated in one ChatGPT pass (about 40 seconds)
PYTHONPATH=. python3 $SP/narrate_chatgpt.py $RUN/short/narration.json
# 2. its own picture: episode.json "short_art" inside tools/ytbot/prompts/story_and_prayer/shorts_background.txt
PYTHONPATH=. python3 $SP/make_art.py short-image $RUN
# 3. render 1080x1920, then the metadata
python3 $SP/render_short.py validate $RUN && python3 $SP/render_short.py render $RUN
python3 $SP/package.py $RUN --short
```

Pick sentences that stand alone and add up to 95 to 140 words (about 35 to 55 seconds with the
pauses). The renderer burns each sentence in as a subtitle (a quoted verse in Candle Glow with its
reference above it), pushes slowly in on the picture and puts the emblem on top; the narration gets
the same gain and limiter rule as the episode. Gate: `render_manifest.json` in `short/`, -19 to -15 LUFS,
peak below -1 dBFS, a frame every 5 seconds with no letter drawn by the image model and the
captions inside the quiet lower third. A Short goes public only after its episode does, because its
Related video is that episode.

With the Gemini alternative, a sentence that is a quotation reaches Gemini with its quotation marks
and comes back without them; `narrate_gemini.py` compares the two without quotation marks, so a
Scripture line is not retried forever. Both narrators must give one voice per video: a Short cut from
an episode uses the episode's narrator.

## 12. Upload and schedule

Only after the owner approves the episode (the pilot format was approved on 2026-12-07). The slot is
always explicit, in America/Cuiaba, at least 60 minutes ahead (see the channel profile's schedule):

```bash
python3 $SP/upload_run.py $RUN --slot "2026-12-07 21:00" --dry-run   # checks everything, touches no browser
PYTHONPATH=. python3 $SP/upload_run.py $RUN --slot "2026-12-07 21:00"
PYTHONPATH=. python3 $SP/upload_run.py $RUN/short --slot "2026-12-08 12:00"
```

It reuses the bot's own upload path in the shared `infinite` profile after reading the channel ID
`UC66uwKFxDZX6iSTHucYW0QQ` from Studio, so the episode gets its custom thumbnail, description, tags and
end screen, and the Short is uploaded and scheduled in one dialog. The landing-page link is stamped by
`site_cta.stamp_meta`. A run that already has a `videoId` in `upload.json` is never uploaded again: only
its schedule is completed, or moved when the requested slot differs from the scheduled one (verified in
Studio). It never publishes immediately. Two follow-ups need the long video to be
public: the Short's Related video and the pinned comments. `follow_up.py` does both and is idempotent:

```bash
PYTHONPATH=. python3 $SP/follow_up.py $RUN   # run after the episode is public, and again after the Short is
```

It changes nothing and exits with 3 while the episode is not public, links the Related video once, and
pins each public video once through the bot's `site-cta` pin path.
