# Paper Diorama films: how to make one, step by step

`tools/paper_film` makes narrated Bible films that look like layered cut paper lit by real light: long 16:9
mini-films and vertical Shorts. Blender builds the sets and renders them; a multiplane camera moves through the
layers; the sound (music, ambience, effects) is computed by the library itself, so it carries no copyright.

It was extracted from the first film made this way, *The Shepherds of Bethlehem* (Whispers From Heaven, 16
minutes), and is written so that an agent can follow it without inventing anything: pick ready-made moments, put
them in order, check, render.

Read in this order: this page, then [ART-DIRECTION.md](ART-DIRECTION.md). Look things up in
[STORIES.md](STORIES.md) (178 ready-made Bible moments), [CATALOG.md](CATALOG.md) (people, props, sets),
[ACTIONS.md](ACTIONS.md) (what things can do) and [SOUND.md](SOUND.md). [THUMBNAILS.md](THUMBNAILS.md) is for
long videos; [NEW-ASSETS.md](NEW-ASSETS.md) is for when something you need does not exist yet.

This tool only makes video files. It never uploads. Uploading stays with the channel pipeline and needs the
owner's request.

## Install once

- Blender 4.2 LTS or newer, unpacked anywhere (no install needed). Tell the tool where it is:
  `export PAPER_FILM_BLENDER=/path/to/blender-4.5-linux-x64/blender` (it also looks on `PATH`, in
  `.local/blender/` and in `/tmp`).
- `ffmpeg` and `ffprobe` on `PATH`.
- Python packages from `requirements-desktop.txt` (numpy, Pillow, torch, faster-whisper).
- A machine with an NVIDIA card renders about ten times faster; the tool switches Blender to it by itself.

Check the installation by building the example Short (about ten minutes):

```bash
python3 -m tools.paper_film check tools/paper_film/examples/do_not_be_afraid_short/film.py
```

## The work, in order

Every command takes the project file. Working files go to `.local/paper_film/<slug>/` (private, never committed).

| # | Step | Command | You are done when |
|---|------|---------|-------------------|
| 1 | Write the narration | (text file, one paragraph per line) | the script reads well aloud and fits the length |
| 2 | Record the voice | `voice FILM.py --script S.txt --read-aloud` | every sentence reports `ok` and the takes are joined |
| 3 | Time the voice | (same command, same run) | it reports 95% or more of the words heard |
| 4 | Write the shot list | edit `FILM.py` | every paragraph has pictures |
| 5 | Validate | `check FILM.py` | it prints "The project is valid." |
| 6 | Look before rendering | `preview FILM.py` | you opened the contact sheet and every shot shows what it should |
| 7 | Render and assemble | `build FILM.py --out FILE.mp4` | it ends with a clean verify |
| 8 | Watch it | open the MP4; pull frames with `still` | picture, voice and music agree |
| 9 | Cover or thumbnail (long videos) | `cover`, `thumbnail` | see [THUMBNAILS.md](THUMBNAILS.md) |
| 10 | Hand off | report the paths and the checks | the owner can review locally |

`build` is `render` + `compose` + `sound` + `export` + `verify`. Each can be run alone and each skips what is
already done and redoes what changed: a shot whose set, options, lights or camera group changed is rendered
again by itself, and the film frames are composed again whenever the cut or a render changed. `--force` is
only for a change the tool cannot see (a prop's code was edited).

### 1. The narration

Plain text, one paragraph per line, in the channel's language (English on Whispers From Heaven). Paragraphs are
the units you will hang pictures on, so keep them short: one thought each.

| Format | Words | Runs | Paragraphs |
|--------|-------|------|------------|
| Short (`"format": "tall"`) | 90 to 150 | 35 to 60 s (Whispers allows up to 120 s) | 6 to 10 |
| Long video (`"format": "wide"`) | follow the channel profile (Whispers: 2,400 to 2,800) | 15 to 17 min | 60 to 90 |

Open on the strongest moment, not on background. Stay with Scripture: quote or retell it faithfully and name the
reference in the description; do not invent miracles, words of Jesus or details the text does not give.

### 2 and 3. The voice

The voice is recorded once and then never changed: no speed-up, no pitch change, no trimming of words. The tool
only adds silence inside the narrator's own pauses (`"pauses"` in the project).

Shorts and long films use the same voice and the same method (owner decision, 2026-11-30): **Gemini reads the
script one sentence at a time, in the owner's two Gemini sessions, and the takes are joined.**

```bash
python3 -m tools.paper_film voice FILM.py --script S.txt --read-aloud
```

What that one command does:

1. Splits every paragraph of the script into sentences (a quotation keeps its closing quote; an ellipsis is a
   pause inside the sentence, not its end).
2. Sends each sentence as one message to Gemini and takes the audio of "Listen" from the page as a file. Nothing
   is recorded from the sound card. The `vocal` bot profile and the Shorts engine's `google-flow` profile share
   the sentences, two tabs each, ten seconds between sentences: about nine sentences a minute, so a Short takes
   two or three minutes and a 200-sentence film about 25. Run it in the background and wait.
3. Keeps a take only if Gemini's reply is exactly the sentence sent and the audio has a plausible pace.
4. Joins the takes with the narrator's own short breaths (0.32 s after a sentence, 0.6 s after a paragraph) into
   `narration/narration.wav`, with one static gain per take so every sentence sits at the same level.
5. Times the voice word by word, as before.

Working files are in `.local/paper_film/<slug>/narration/`: `sentences.json` (the script as it was sent),
`voice/<id>.wav` (one take per sentence, `p003s01` is paragraph 3, sentence 1), `narration.wav` and
`timeline.json`.

Rules:

- **Write the delivery into the script.** Gemini reads what is written: an ellipsis is a held pause, a comma is a
  breath, a full stop ends the thought. Capitals are for names only. Do not add stage directions.
- **Run it again after any edit.** A take follows its sentence by its words, so only new or changed sentences are
  recorded; the rest are kept. A changed pause needs no recording at all.
- **One sentence sounds wrong?** Change its punctuation (or delete `narration/voice/<id>.wav`) and run the same
  command.
- **Never raise the pace.** Six tabs with no pause tripped Google's robot check on 2026-11-30 after about 165
  messages. If Google shows that check, a sign-in page or a first-use notice, the tool stops that profile, opens
  one visible window on it for the owner, goes on with the other profile, and tells you if sentences are still
  missing. Then stop and tell the owner; run the same command again after they close the window. Never click
  through such a page and never retry in a loop.
- **Both profiles must speak with the approved voice.** It was checked on 2026-11-30 and they are identical. Check
  again only when a profile or its Google account changes:
  `PYTHONPATH=. python3 scripts/nine_dollar_popcorn/narrate_gemini.py --check-voice`
- **It works from a git worktree.** Unlike the ChatGPT capture, nothing here depends on the capture extension.

The film file can tune the voice step with `"voice"`: `{"profiles": ["vocal", "google-flow"], "tabs": 2,
"pause": 10, "sentence_gap": 0.32, "paragraph_gap": 0.6}`. Leave it out unless the owner asks.

Two older ways remain for a film that must match an earlier one, chosen with `--engine`:

- `--engine gemini`: the whole Short in one Gemini Read aloud (the Gemini app refuses long texts).
- `--engine chatgpt`: the ChatGPT Read aloud voice of the first long film. Run it from the main checkout: the
  capture extension in the legacy browser is identified by that checkout's `dist/chrome` path, so a git worktree
  cannot see the capture (capture there and pass the file with `--audio`).
- A narration you already have: `voice FILM.py --script S.txt --audio narration.aac`.

`voice` prints how many script words it heard. Under 95% means the capture is cut short or is not this script:
capture again, do not continue.

### 4. The shot list

Copy an example and change it:

- Short: `tools/paper_film/examples/do_not_be_afraid_short/film.py` (9 shots, 62 s)
- Long: `tools/paper_film/examples/shepherds_of_bethlehem/film.py` (149 shots, 16 min)

A project file defines `FILM`:

```python
from tools.paper_film.direction import A, E, P, FIRE, act, shot
from tools.paper_film.moments import moment

FILM = {
    "slug": "peace-be-still-short",          # lower-case-with-dashes; names the working folder
    "title": "Peace, Be Still",
    "channel": "whispers-from-heaven",
    "format": "tall",                        # "tall" = 1080x1920 Short, "wide" = 1920x1080 long video
    "language": "en",
    "pauses": {"default": 0.3, "pre_roll": 0.6, "tail": 2.0},   # long videos: 0.75 / 3 to 5 / 6 to 13
    "voice_gain_db": 0.8,                    # Whispers Shorts only
    "shots": [
        moment("jonah_storm", "s01_storm", 0.0),                              # a ready-made moment, as it is
        moment("storm_calmed", "s02_calm", A(2, "Peace"), pace=1.2),          # starts on the word "Peace"
        shot("s03_shore", P(4), ["sea", {"time": "dawn", "boat": True}],      # a plain shot of a set
             [[0.5, 4.6, 14.0], [0.5, 4.3, 12.0]], sound={"bed": "sea", "mood": "peace"}, trans=["dissolve", 1.0]),
    ],
}
```

**When a shot starts** (`at`, the second argument):

- `P(3)` the start of paragraph 3 (paragraphs count from 0), `P(3, 0.2)` 0.2 s early;
- `A(3, "five loaves")` the moment those exact words are spoken in paragraph 3;
- `E(3, 0.5)` half a second after paragraph 3 ends;
- a plain number of seconds (use only for the first shot, `0.0`, and for films without narration).

A shot lasts until the next one starts. Tie shots to words, not to the clock: if the voice is captured again,
the cut still fits.

**What a shot shows**, from easiest to most work:

1. A ready-made moment: `moment("name", "shot id", when)`. Find one with
   `python3 -m tools.paper_film moments bread` or in [STORIES.md](STORIES.md). Options: `layout="wide"` in a
   16:9 film, `time="night"`, `pace=1.5` (slower actions), `cast={...}` and `extras=[...]` to add things,
   `actions=[...]` to add actions, `cam=[[x, z, d], [x, z, d]]` for another camera, `trans=[...]`.
2. A plain shot of a set: `shot(id, when, ["set", {options}], camera, ...)`. Sets and their options are in
   [CATALOG.md](CATALOG.md). These "layered" shots are fast to render and should be most of a long film.
3. Your own action shot: a set plus `native=act({...}, {...})`. Verbs are in [ACTIONS.md](ACTIONS.md).

**The camera** is `[[x, z, distance], [x, z, distance]]`: where it starts and where it ends. It always moves a
little; a frozen frame looks dead.

| Distance | Wide film shows | Tall Short shows | Use for |
|----------|-----------------|------------------|---------|
| 18 to 22 | the whole set | the whole set with a lot of sky | opening, endings, "the whole world" |
| 11 to 16 | a group in its place | a group, full height | most story shots |
| 7 to 10 | two or three people | one or two people | meetings, miracles |
| 3.5 to 6 | one person, one object | a face-size detail | the turn of the story |

`x` is left/right (0 is the middle), `z` is the height the camera looks at (people stand near 2.3; look at 3 to
3.5 for people, 5 to 8 for the sky). Keep the two distances within a factor of 1.8 of each other. In a tall
Short everything important must sit within 2.5 units left or right of the camera's `x`.

**Other keys of a shot**

| Key | Example | Meaning |
|-----|---------|---------|
| `trans` | `["dissolve", 1.0]`, `["dip", 1.6]` | how the shot arrives (default: a cut). Dissolve = time passes or place changes gently; dip to black = a chapter ends |
| `dof` | `[1.5, 0.3]` | depth in focus and blur strength (layered shots): softens what is not the subject |
| `state` | `{"glory": 1.0, "fire": 0.5}` | the set's lights for a layered shot |
| `**FIRE` | | the fire in the set flickers (layered shots with a fire) |
| `ease` | `"smooth"`, `"in"`, `"out"` | how the camera move accelerates |
| `plates` | `"s03_field"` | reuse the layers of another shot of the same scene (its render is widened to hold this camera too). Rarely needed: identical scenes with nearby cameras already share by themselves |
| `sprites` + `move` | `**walk(CAST, 0.16)` | people who walk in a layered shot |
| `native` | `act(...)`, `{"name": "sunrise"}` | Blender animates this shot frame by frame |
| `overlay` | `"rain"`, `"snow"`, `"motes"`, `"embers"` | weather drawn over the shot |
| `sound` | `{"bed": "night", "mood": "peace", "sfx": [["bell", 1.0]]}` | what is heard ([SOUND.md](SOUND.md)) |

### 5 and 6. Check, then look

`check` explains every problem in a sentence (an unknown set, a phrase that is not in the narration, a camera
too far, an action that names something that is not in the shot). Fix them all.

`preview` renders one small still of every shot (three quarters of the way through it) and tiles them into
`.local/paper_film/<slug>/preview/contact_sheet.jpg`. Open that image. For each shot ask: is the subject inside
the frame? Is it large enough? Is it too dark to read? Does it differ from the shot before? Fix the project and
preview again (`--shot ID` previews only the ones you changed; `--at 0.2` looks earlier in the shots). Never
skip this step: a wrong shot found here costs seconds, found after `build` it costs minutes.

### 7. Build

```bash
python3 -m tools.paper_film build FILM.py --out /home/iiii/Downloads/<title-in-dashes>.mp4
```

Rough times on the reference machine (NVIDIA laptop GPU, nothing else running): a layered shot renders in 4 to
12 seconds whatever its length; a native shot takes about 0.5 to 1 second per frame (a 6-second moment: 2 to 3
minutes); the multiplane camera runs near real time. `--workers 3` uses three Blender processes. When other
jobs share the GPU everything is several times slower.

What makes a film fast, in order of weight:

1. **Few native shots.** They cost a hundred times more per second of film than layered shots. Keep them for
   moments where something really moves or the light really changes (5 to 8 in a long film, each 8 seconds or
   less). A set that only needs to sit there with its fire flickering is a layered shot, not a `hold`.
2. **Capture the next narration while the current film renders.** Capture uses the browser, rendering uses the
   GPU; they do not compete.
3. **Look at `preview` before `build`**, so nothing is rendered twice.

The tool already does the rest by itself: shots that show exactly the same scene from nearby cameras share one
render; every layer is rendered by its own camera, only as wide as its shots need (far layers small, the layer
people stand on always at full sharpness); the picture is encoded once, at delivery quality, and the export
only joins the pieces; the sound is mixed while the GPU renders.

`verify` must report a clean decode, a voice offset under 40 ms and cuts on their expected frames. The export
is H.264 High + AAC at 30 fps with no subtitle track; the films carry no burned-in captions.

### 8. Watch it

Pull finished frames at any point: `python3 -m tools.paper_film still FILM.py SHOT_ID out.png --at 0.5`. Look at
the first second (is the opening strong?), every transition, and the last shot. An agent that cannot hear must
say so in its report: the levels are measured, but only a person can judge the music.

### 10. Hand off

Save the MP4 (and for long videos the cover PNG) with a file name made from the title, and report: the two
paths, duration, resolution, the verify lines, the cover's frame time, and anything you could not check.
Do not upload unless the owner asked; when they do, use the channel's own upload path and rules
([Shorts](../SHORTS.md), [upload recovery](../UPLOAD-RECOVERY.md)), verify the channel id first and never
upload the same file twice.

## Troubleshooting

| Message | Meaning | Do |
|---------|---------|----|
| `Blender 4.2 or newer was not found` | no Blender | unpack one and set `PAPER_FILM_BLENDER` |
| `cannot place 'at': the words '...' are not in paragraph N` | the phrase is not spoken there | copy the words from `script.txt`; check the paragraph number (first line is 0) |
| `this anchor needs the narration timing` | `voice` has not run | run step 3, or use seconds |
| `lasts only 0.4s` | two shots start almost together | move or delete one |
| `the camera travels from 20 to 6` | too much zoom for layers | bring the distances closer or make the shot native |
| `action 'move' names 'breads'...` | no such thing in the shot | use a cast name, an extra's `name`, or a set part from CATALOG.md |
| `FAILED <shot>` during render | Blender raised an error for that shot | run `preview FILM.py --shot <shot>` and read the error above the line |
| `chunks hold N frames but the timeline needs M` | the cut changed after compose | run `compose FILM.py` again |
| a shot is black or empty in the preview | camera looks away from the set, or everything is hidden | compare the camera with the set's preview camera in CATALOG.md |
| render is very slow (several seconds per frame) | Blender is on the integrated GPU | check `nvidia-smi`; the tool sets the offload variables when it finds it |

## How it is put together

| File | Role |
|------|------|
| `direction.py` | the project format, anchors, validation, the timeline that only adds silence in pauses |
| `moments.py` | the ready-made Bible moments (data) and `moment()` |
| `blender/stage.py` | paper, palette, depth scaling, lights, camera |
| `blender/sky.py`, `nature.py`, `buildings.py`, `animals.py`, `people.py`, `objects.py`, `light.py`, `story.py` | every prop |
| `blender/sets.py` | every place |
| `blender/actions.py`, `natives.py` | the verbs and the whole-shot animations |
| `blender/render.py` | runs inside Blender: layers, native frames, catalog sheets, preview stills |
| `compose.py` | the multiplane camera (PyTorch) |
| `narration.py` | word timing (faster-whisper) |
| `sound.py`, `mixer.py` | original instruments, moods, beds, effects; the mix with voice ducking |
| `finish.py` | export, verify, cover, thumbnail |
| `docs.py` | regenerates CATALOG, ACTIONS, STORIES and SOUND from `catalog.json` and the data |
