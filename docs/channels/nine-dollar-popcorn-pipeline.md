# Nine Dollar Popcorn — exact production pipeline

> **Retired on 2026-12-07.** The owner converted this channel into
> [Story & Prayer](story-and-prayer.md). No pricing video is produced or uploaded any more;
> this page stays as the reference for the storyboard kit.

For any agent producing an episode. Follow the steps in order; each one has a gate. The channel
rules are in [the profile](nine-dollar-popcorn.md), the creative rules in
[the playbook](nine-dollar-popcorn-playbook.md) and every file format in
[the storyboard contract](nine-dollar-popcorn-storyboard.md).

Hard rules, valid at every step:

1. A number, date, price or company claim exists only if it is in `facts.json` with a source.
2. Text and numbers on screen are drawn by code. Image models never draw them.
3. The narration is never time-stretched, pitch-shifted, compressed or limited.
4. **Never upload, schedule or publish without the owner's approval.** A finished episode waits
   for the owner to ask for its upload.
5. One episode at a time in the Gemini browser profile; never start the same step twice.
6. If Google shows a robot check, a sign-in page or a first-use notice, stop. One visible window
   opens for the owner; never answer a check, accept a notice or retry past it.

All commands run from the repository root. `RUN` is the episode folder:

```bash
RUN=.local/ytbot/channels/nine-dollar-popcorn/runs/why-movie-popcorn-costs-9
KIT=scripts/nine_dollar_popcorn
```

## Step 0 — Tools and libraries (once per workstation)

Needs `ffmpeg`, `inkscape`, the Fira fonts in `/usr/share/fonts/opentype/fira` (Debian/Ubuntu:
`fonts-fira-sans`, `fonts-fira-mono`), and the Python packages `skia-python`, `numpy`, `scipy`,
`fonttools` and `playwright`.

```bash
python3 $KIT/build_art.py      # props, backgrounds, cards -> .local/ytbot/library/nine-dollar-popcorn/art
python3 $KIT/build_audio.py    # effects and music beds    -> .local/ytbot/library/nine-dollar-popcorn/audio
```

Gate: both commands print their counts and `art/manifest.json` and `audio/manifest.json` exist.

## Step 1 — Topic

Pick one everyday thing with a pricing puzzle that public sources can document
(`tools/ytbot/prompts/nine_dollar_popcorn/topics.txt` suggests candidates). Check the catalog so
the subject is not a repeat. Create `RUN` and write the working title to `$RUN/topic.txt`.

Gate: you can state the episode's question in one sentence a twelve-year-old understands.

## Step 2 — Research and fact ledger

Write `$RUN/facts.json`. One entry per figure or factual claim the episode will use:

```json
{
  "facts": {
    "f01": {
      "claim": "What the fact says, in one sentence",
      "value": "$9.00",
      "source_name": "Publisher and document name",
      "source": "https://…",
      "published": "2026-03-14",
      "accessed": "2026-11-30",
      "quote": "The exact sentence or table row the value comes from"
    }
  }
}
```

- Prefer primary sources (annual reports and 10-K filings, regulators, court documents), then
  reporting from established outlets. Never a forum post, an unsourced blog or another video.
- Copy the supporting quote. A fact without a quote is not a fact.
- When sources disagree, record both and present a range, or drop the figure.
- Never compute a new number from two sources unless the calculation itself is written into
  `claim` and both inputs are ledger entries.

Gate: every entry has `source` and `quote`. Aim for 12 to 25 entries.

## Step 3 — Script

Send `tools/ytbot/prompts/nine_dollar_popcorn/article_header.txt`, then `Theme: <topic>`, then
the ledger, to the writing model. Save the result as `$RUN/article.txt`.

Gate: 1,900 to 2,900 words; no heading or list; every figure in the text is in the ledger with
the same value; the first two sentences contain the price and the "obvious answer is wrong"
claim; nothing reads as financial advice. Fix the script, never the ledger.

## Step 4 — Narration, sentence by sentence

The recommended way is one `$RUN/episode.json` that lists the scenes in order with the
sentences spoken over each (format in the storyboard contract). It keeps picture and voice
aligned by construction and replaces writing Steps 4 and 5 files by hand:

```bash
python3 $KIT/build_episode.py $RUN/episode.json   # writes narration.json, storyboard.json, article.txt
```

Each sentence carries its delivery in `say` and the silence after it in `pause`. Then:

```bash
PYTHONPATH=. python3 $KIT/narrate_gemini.py $RUN/narration.json
```

It opens Gemini tabs in the owner's two signed-in Gemini sessions (`--profiles vocal,google-flow`
by default: the `vocal` bot profile, which holds the Gemini Pro account, and the Shorts engine's
own profile). They share the sentences, so neither carries the whole load. Each sentence is one
message; the audio of "Listen" is taken from the page as a file; the result is `voice/<id>.wav`,
`narration.wav` and `timeline.json`. The default pace is two tabs per profile with ten seconds
between sentences, about 9 sentences a minute in total and 4.5 per account, so a 150-sentence
episode takes about 17 minutes. Run it in the background and wait for it; do not raise `--tabs`
or lower `--pause` to save time.

Both profiles must speak with the voice the owner approved. Check it once whenever a profile is
added or its Google account changes, never per episode:

```bash
PYTHONPATH=. python3 $KIT/narrate_gemini.py --check-voice $RUN/narration.json
```

It records one fixed line in each profile and compares it with the approved reference in
`.local/ytbot/gemini-voice.json` (length, pitch and spectrum; the same voice reproduces the line
exactly). If a profile differs, do not narrate with it: pass `--profiles` with the matching one
only and tell the owner.

Gemini has changed how "Listen" delivers its audio: one audio blob until 2026-12-01, an MP3 stream
fed to a MediaSource since 2026-12-07. The page hook keeps both, so a take is still a clean file.
The new delivery also reads differently: on 2026-12-07 the fixed line came back with the same
spectrum (0.998) and pitch (x0.99) but 10% longer, which the check reports as DIFFERENT. When no
profile matches, narrate nothing: only the owner can approve a new read as the reference, after
hearing both takes (`.local/ytbot/gemini-voice-check/`). Never edit `gemini-voice.json` to make a
check pass.

Every take is checked before it is kept: Gemini's reply must be exactly the sentence that was
sent, and the audio must have a plausible pace. Existing takes are kept across runs, and when the
script is edited each take follows its sentence by its words, so a second run only records what
is new or changed.

```bash
PYTHONPATH=. python3 $KIT/narrate_gemini.py $RUN/narration.json --only s07,s19   # redo two sentences
PYTHONPATH=. python3 $KIT/narrate_gemini.py $RUN/narration.json --assemble-only  # after editing pauses
```

Gate: every `voice/<id>.txt` equals the text that was sent; no take is slower than 1.5 or faster
than 5 words per second; `timeline.json` lists every sentence.

### Narration notes

Measured on 2026-11-30. The owner listened to the test and approved the voice and the format
the same day.

- **Pace limit.** Episode 1 ran six tabs with no pause, about 8 sentences a minute. After about
  165 messages in 25 minutes Google replaced Gemini with its "unusual traffic" robot check for
  the whole network. Three takes just before it were Gemini error messages read aloud ("Sorry,
  something went wrong"), which is why replies are now compared with the sentence. The safe
  ceiling is not known: stay at the default, and read `.local/ytbot/gemini-narration-rate.jsonl`
  (one line per run: pace and outcome) before proposing a faster pace to the owner.
- **Robot check.** The profile that got it stops, its sentence goes to the other profile, the
  takes are kept, and one visible window opens on the stopped profile. The owner clears the
  check and closes the window; if sentences are still missing, run the same command again.
  Never click through the check.
- **First-use notice.** A Google account that has never used Gemini shows a "Get started" notice
  with data settings. It is the owner's to accept, in the same visible window.

- The audio arrives as an `audio/ogg` blob, so nothing is recorded from the sound card and tabs
  do not interfere. 13 sentences took 3 min 33 s in 5 tabs, with one automatic retry.
- Delivery is steered only by the text. On one test sentence, an ellipsis made the take 19%
  longer, capitals with an exclamation mark widened the pitch range, and a question added a
  0.16 s pause. It is modest control, not acting direction.
- The real gain is timing: every sentence has an exact start and end, pauses are chosen per
  sentence, and one bad sentence is redone without touching the rest.
- If Gemini is signed out or refuses, stop and report. Do not switch voice mid-episode.

## Step 5 — Storyboard

Write `$RUN/storyboard.json`. Each scene names the sentences it covers, so its start and end
come from `timeline.json`. Choose scene types with the playbook's scene grammar.

```bash
python3 $KIT/preview.py $RUN                      # one late frame of every scene -> $RUN/qc/sheet-*.png
python3 $KIT/render_storyboard.py validate $RUN/storyboard.json --facts $RUN/facts.json
python3 $KIT/render_storyboard.py frame $RUN/storyboard.json --at 42.0 --out $RUN/qc/frame-42.png
```

`preview.py` works before the narration exists (it estimates the timing from the script), so
run it as soon as the episode file is written, look at every sheet, and fix the pictures before
recording anything. Run it again after the narration for the real timing.

Gate: validation passes with `--facts`; no scene is longer than 12 seconds; you have looked at
one frame of every scene type used and at every scene that shows a number.

## Step 6 — Render

```bash
python3 $KIT/render_storyboard.py render $RUN/storyboard.json --out $RUN/video.mp4
```

About 1.5 times faster than real time on the reference workstation (a 59 s test took 38 s; a
15-minute episode takes about 10 minutes). Gate: the file plays to the end, the duration matches
the timeline, loudness is between -19 and -15 LUFS and the peak is below -1 dBFS:

```bash
ffmpeg -hide_banner -nostats -i $RUN/video.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:"
```

## Step 7 — Thumbnail and metadata

```bash
python3 $KIT/render_storyboard.py thumbnail --prop popcorn_plain --price '$9' \
  --words "WHO GETS IT?" --accent WHO --out $RUN/thumbnail.png
```

Generate metadata with `tools/ytbot/prompts/nine_dollar_popcorn/metadata.txt` and save
`$RUN/metadata.json` (`title`, `description`, `hashtags`, `tags`). Append to the description a
"Sources" list from `facts.json` and chapter timestamps from the storyboard's `chapter` scenes.

Gate: title at most 70 characters; the thumbnail price is a ledger value; three words or fewer.

## Step 8 — Shorts cut

Copy the strongest 35 to 50 seconds of scenes into `$RUN/short-01/storyboard.json` with their own
`narration.json` (reuse the takes by copying `voice/`), set `tall_title`, and render:

```bash
python3 $KIT/render_storyboard.py render $RUN/short-01/storyboard.json --out $RUN/short-01/video.mp4 --tall
```

The Short's last sentence leads back into its first, and it never shows a figure the long video
does not show.

## Step 9 — Quality check and hand-off

1. Watch the whole video once at normal speed. Stop at anything that is static for more than
   12 seconds, any number without the source bar, any mispronounced name.
2. Open the thumbnail at 320 pixels wide: the object and the price must still read.
3. Run the playbook's checklist.
4. **Stop.** Report to the owner: paths, duration, loudness, scene count, fact count, and
   anything you were unsure about. Never upload, schedule or publish on your own.

## Step 10 — Upload (owner-approved only)

After the owner approves:

```bash
PYTHONPATH=. python3 $KIT/upload_run.py $RUN                          # next free 21:00 slot
PYTHONPATH=. python3 $KIT/upload_run.py $RUN --slot "2026-12-02 21:00"
```

It runs the bot's own upload path in the `infinite` profile: `account.ensure_channel` must show
Nine Dollar Popcorn and `UC66uwKFxDZX6iSTHucYW0QQ` before anything is sent, the video is
uploaded once, then details, thumbnail, "not made for kids", checks, end screen and schedule
follow [upload recovery](../UPLOAD-RECOVERY.md). A run whose `upload.json` already has a video
id is never uploaded again: the command only completes its schedule. Never retry an uncertain
upload blindly; read `upload.json` and Studio first.

If Studio refuses the custom thumbnail, the video is still scheduled and `upload.json` records
`"customThumbnail": false`. A channel that has not done YouTube's one-time verification (a phone
check only the owner can do) cannot take a custom thumbnail or clickable links. Tell the owner,
and after they verify run:

```bash
PYTHONPATH=. python3 $KIT/upload_run.py $RUN --details    # thumbnail, tags, end screen; no upload
```

## What episode 1 taught

Episode 1 ("Why Movie Popcorn Costs Almost as Much as the Ticket", 98 scenes, 149 sentences,
9:16) is the worked example. Its run folder holds the files to copy from: `episode.py` (scenes,
sentences and cues in one place), `facts.json` (40 entries) and `make_metadata.py` (chapters and
sources from the storyboard).

- **Length.** The approved voice reads about 20 characters a second, faster than a human
  narrator. 1,680 words came to 9 minutes. Aim for 1,700 to 2,300 words (9 to 12 minutes) and
  never under 1,500, so the video clears 8 minutes with room to spare. Never pad to get there:
  add a sourced beat.
- **Research first, in parallel.** Three research agents with narrow briefs (company filings;
  the explanation and the reporting; history and the newest twist) returned in 6 to 14 minutes.
  Then re-open every headline figure yourself on the source page. One figure in episode 1 sat
  behind a paywall and could not be re-read; its ledger entry says so.
- **Derived numbers.** A calculation is allowed only from two ledger entries, with the
  arithmetic written in the claim and "our arithmetic" in the source bar.
- **Quotes.** Put a short quote on screen only from a public filing or a government page.
  Paraphrase articles and name the outlet.
- **Cues.** Give every chart, list, flow, comparison and big number a `cue`. Check every cue
  word really is in its sentence; a missing word silently falls back to the sentence start.
- **Scene length.** Keep a still scene under about 24 words. Split a long sentence into two
  sentences and two scenes rather than letting one frame sit.
- **Takes.** Three takes of the first run were Gemini error messages and one was cut off. The
  narrator now rejects them, but still read its summary: every sentence must report `ok`.
- **End screen.** End with the `end_card` scene carrying the sign-off and a second `end_card`
  with `"hold": 12, "transition": "cut", "auto_sfx": false`, so the end screen has room.
- **Review sheet.** Before narrating, render one late frame of every scene with an estimated
  timeline and look at all of them. Clipped labels and empty charts are cheap to fix then.

## What episode 2 taught

Episode 2 ("Why Printer Ink Costs So Much More Than the Printer", 106 scenes, 152 sentences,
9:55) was produced by a second agent from a written brief and then reviewed.

- **Sale prices.** A store page can show a sale price. Record both the sale and the list price
  in the ledger, say "on sale" in the voice and on screen, and never call a calculation "at
  list prices" when one side is discounted.
- **Captions no stronger than the source.** "HP was ordered to change the packaging", not "HP
  had to"; "HP says" on anything read from the company's own page.
- **Narration takes two passes.** The first pass recorded 141 of 152 sentences in 52 minutes at
  the default pace; the same command, run again, filled the gaps. Plan for the second pass and
  never raise the pace to avoid it.
- **Re-read in the browser.** A page that renders blank still has its price in the HTML; read
  the page source there rather than trusting a summary of it.

## Troubleshooting

| Problem | Action |
| --- | --- |
| `... is missing; run build_art.py first` | Run Step 0. The library is private, reproducible state. |
| `Google's robot check stopped: <profile>` | A visible window is open on that profile. Tell the owner; rerun the same command after they clear it and close the window. |
| `the '<profile>' profile is open in a visible window` | The owner has not closed the window yet. Wait; never close it for them. |
| `these profiles do not speak with the approved voice` | Narrate with the matching profile only (`--profiles`) and tell the owner. |
| `Gemini composer not found` | A sign-in page or a first-use notice is in the way. Open the visible window for the owner and stop. |
| `Gemini answered something else` | Gemini returned an error or an edited sentence. The run already retried once; rerun later for the gaps. |
| `no audio came back` on every sentence | The reply was right but "Listen" did not reach the page hook: Gemini changed its audio delivery. Stop the run, send one sentence with the browser's network view open, and extend the hook; never fall back to recording the sound card. |
| A "Keep in mind" or other first-use card on the Gemini page | The session contract applies: do not click it. Tell the owner, and narrate with the other profile meanwhile. |
| `this account is busy` | A batch is using that upload profile. Wait for it; never run two jobs in one profile. |
| A sentence sounds wrong or adds words | Edit its `say` text and rerun with `--only <id>`. |
| `scene X: shows numbers but cites no fact id` | Add `"facts": ["f03"]` to the scene, or remove the number. |
| A scene is longer than 12 seconds | Split it at a sentence boundary and give the second half a different scene type. |
| A prop is missing | Add it to `props_*.py` and rebuild (storyboard contract, "Adding to the library"). |
| Loudness below -19 LUFS after the render | The voice's peaks capped its gain. Lift the finished mix without touching the picture: `ffmpeg -i video.mp4 -c:v copy -af volume=1.5dB -c:a aac -b:a 192k -movflags +faststart out.mp4`, then measure again. Keep the peak below -1 dBFS. |
| The closing card is silent | Fixed in the renderer (the music used to stop with the voice). Episode 1 was published that way; never re-upload it for this. |
