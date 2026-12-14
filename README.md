# YoutubeBot

A local Linux video workflow with three existing surfaces: the Firefox/Chrome ChatGPT
audio-capture extension, the Python/PySide6 video studio, and the resumable YouTube
production/upload/scheduling bot. Extension behavior, video engines, voices, prompts,
subtitles, metadata, end screens and scheduling stay unchanged. The account manager and
ZaturoBot adapter are additive.

For coding agents: start with [AGENTS.md](AGENTS.md), then [the component map](docs/ARCHITECTURE.md).
There is no agent harness, dynamic rule tree or required Git-hook framework.

## Install on Ubuntu/Debian

From the permanent project folder, run `bash scripts/install-linux.sh`. This prepares the
desktop app and a dedicated browser that loads the Chrome extension automatically, keeps
existing accounts, and opens the guided account manager. No folder selection is needed.
See [installation, sign-in and recovery instructions](docs/INSTALL-LINUX.md).
With Codex installed, thumbnails, metadata and automatic topic suggestions use [Codex media](docs/CODEX-MEDIA.md):
Terra low by default, or Luna 6 low. ChatGPT handles article generation; narration audio is local ZONOS3-Mini for every channel (see [ZONOS narration](docs/ZONOS-NARRATION.md)).

## Existing workflows

Firefox: load `manifest.json` from `about:debugging#/runtime/this-firefox`.
Chrome: `npm ci && npm run build:chrome`, then load `dist/chrome` as an unpacked extension.
Read [the Chrome guide](docs/CHROME-EXTENSION.md) and [extension user guide](docs/USER-GUIDE.md).

Video studio: install the tested Python desktop dependencies in your own virtualenv,
then run `python app_desktop.py` or `bash scripts/launch-desktop-app.sh`. Existing Classic,
Auto AI Story, narration, subtitles, background and rendering controls remain available.
See [video modes](docs/STANDARD-MODE.md) and [local narration](docs/LOCAL-NARRATION.md).
Optional GPU/model engines retain their existing setup; dependencies/caches are not
silently substituted with another model or voice.

```bash
python3 -m venv .venv
# Select the official PyTorch CPU/CUDA wheel appropriate for this PC first.
.venv/bin/python -m pip install -r requirements-desktop.txt
.venv/bin/python app_desktop.py
```

YouTube production keeps its existing command and channel-specific behavior:

```bash
python3 -m tools.ytbot run --channel fallem-prince --count 1
python3 -m tools.ytbot community --channel fallem-prince
python3 -m tools.ytbot comments
python3 -m tools.ytbot site-cta --channel reflection all --dry-run   # storyandprayer.com link, docs/SITE-CTA.md
python3 -m tools.ytbot repair-details --channel story-and-prayer --dry-run   # file-name titles, docs/UPLOAD-RECOVERY.md
python3 -m tools.ytbot commercial open --network mercadolivre
python3 -m tools.ytbot commercial status --network mercadolivre
python3 -m tools.ytbot commercial maps login
python3 -m tools.ytbot commercial maps research --city "Lucas do Rio Verde" --state MT --limit 10
python3 -m tools.ytbot commercial maps verify --run lucas-do-rio-verde
python3 -m tools.ytbot commercial maps export --run lucas-do-rio-verde
python3 -m tools.ytbot commercial sales check --network whatsapp
python3 -m tools.ytbot commercial sales activate --network whatsapp --all
python3 -m tools.ytbot commercial sales simulate --network whatsapp --text "Quanto custa?"
python3 -m tools.ytbot commercial sales run --network whatsapp --live --prospect --limit 3
python3 -m tools.ytbot commercial sales queue list --network whatsapp
python3 -m tools.ytbot commercial sales queue send --network whatsapp --live --limit 1
python3 -m tools.ytbot commercial lanchonete check --network whatsapp
python3 -m tools.ytbot commercial lanchonete simulate --network whatsapp --at 19:00 --text "oi"
python3 -m tools.ytbot commercial lanchonete run --network whatsapp --live --once
python3 -m tools.ytbot social open --network x
python3 -m tools.ytbot social open --network instagram
python3 -m tools.ytbot social status --network x
python3 -m tools.ytbot social stop --network x
python3 -m tools.ytbot social agenda --network x
python3 -m tools.ytbot social quota --network x
python3 -m tools.ytbot social discover --network x --product abastevo --days 7
python3 -m tools.ytbot social reply --network x --for-post P01 --url <status-url> --file <reply.txt> --dry-run
python3 -m tools.ytbot social post --network x --id P01 --dry-run
python3 -m tools.ytbot catalog --channel whispers-from-heaven
python3 -m tools.ytbot check "An exact topic" --channel zaflas
```

A channel is always explicit. Uploads remain scheduled, never immediately public, with
the existing 00:00/12:00 slots, audience policy, thumbnail and end-screen elements.
Read [the full pipeline](tools/ytbot/README.md) before running real production.

The storyboard kit produces a video scene by scene instead of through the batch. Its first
channel, Nine Dollar Popcorn, became Story & Prayer on 2026-12-07, so the kit no longer uploads:

```bash
python3 scripts/nine_dollar_popcorn/build_art.py
python3 scripts/nine_dollar_popcorn/build_audio.py
python3 scripts/nine_dollar_popcorn/build_episode.py RUN/episode.json
PYTHONPATH=. python3 scripts/nine_dollar_popcorn/narrate_gemini.py RUN/narration.json
python3 scripts/nine_dollar_popcorn/render_storyboard.py validate RUN/storyboard.json --facts RUN/facts.json
python3 scripts/nine_dollar_popcorn/render_storyboard.py render RUN/storyboard.json --out RUN/video.mp4
```

See [its exact pipeline](docs/channels/story-and-prayer-pipeline.md) and the
[Story & Prayer channel profile](docs/channels/story-and-prayer.md).

### Paper Diorama films (cut-paper Bible mini-films and Shorts)

```bash
python3 -m tools.paper_film moments sea                       # search the 178 ready-made Bible moments
python3 -m tools.paper_film check   FILM.py                   # validate a project
python3 -m tools.paper_film preview FILM.py                   # one still per shot on a contact sheet
python3 -m tools.paper_film voice   FILM.py --script S.txt --audio NARRATION
python3 -m tools.paper_film build   FILM.py --out FILE.mp4    # render, compose, sound, export, verify
```

Blender 4.2+ is found through `PAPER_FILM_BLENDER`. Nothing is uploaded. Start with
[docs/paper-film/README.md](docs/paper-film/README.md).

## Accounts, channels and video history

Click **Contas e canais do YouTube** in the existing video studio, or run:

```bash
python3 -m tools.ytbot accounts ui
python3 -m tools.ytbot accounts add --id work --label "Work account"
python3 -m tools.ytbot accounts connect --account work
python3 -m tools.ytbot accounts bind --account work --channel fallem-prince --verify-browser
python3 -m tools.ytbot run --channel fallem-prince --account work --count 1
python3 -m tools.ytbot run --channel whispers-from-heaven --account legacy \
  --upload-account youtube-2 --count 1
python3 -m tools.ytbot shorts --channel zaflas --count 12 --per-day 2
python3 -m tools.ytbot distribute --count 20
python3 -m tools.ytbot cleanup
```

Sign in yourself in the visible dedicated browser, then close that browser before
starting a batch. Each account has a private separate profile. The window groups channels,
video titles, schedules and run history without renaming original media or rewriting the
pipeline. A selected channel must match its actual YouTube ID; a matching name is not enough.
Optional read-only OAuth discovers channel identity using a Google Desktop client and
system-browser consent with PKCE/state. It does not replace the existing Studio uploader.
See [account setup](docs/ACCOUNTS.md).

## Production with automatic recovery

```bash
python3 -m tools.ytbot produce --id next-edition --long 10 --shorts 10
python3 -m tools.ytbot produce --id next-edition --status
python3 -m tools.ytbot produce --id next-edition
```

The first invocation fixes the topics and slots in a private edition record. The job runs
up to two channels at once, retries interrupted stages, and resumes a Studio draft by video
ID. The status command returns JSON. Reuse the same edition ID after a restart or after
signing in. Add a prepared documentary with `--documentary CHANNEL/RUN` in the same
invocation. See [production and recovery](docs/UPLOAD-RECOVERY.md#production-editions).

## ZaturoBot service and private migration

`python3 -m tools.ytbot.service capabilities` exposes the bounded local adapter.
Reads return channel profiles and local run summaries. Explicit scheduled-batch requests
are durable/idempotent jobs; acceptance is not completion. Status polling reports actual
completion/evidence or uncertainty without repeating an unknown upload. No raw shell,
Google token or browser cookie is exposed. See [service contracts](docs/SERVICE.md).

Private `.local/` state and ignored media must travel encrypted outside Git. Preserve
original files, keep account/browser state private and reauthenticate on the destination
when the OS keyring differs. Rebuild dependencies/model caches rather than copying a
virtualenv. See [migration](docs/MIGRATION.md).

## Verify

```bash
npm ci
npm run verify
```

This runs strict extension lint, Python compilation, existing/new Node and Python tests,
both extension packaging checks and a Git-visible private-path/key guard. Tests use fake
accounts and never publish videos or contact live Google services. GPU/model/physical
Google sign-in acceptance is separate from hermetic tests. See [verification](docs/VERIFICATION.md).


ZaturoBot can also request generation-only batches through the fixed service CLI. The
actor verifies the dedicated Google/ChatGPT sessions before work and returns precise
bounded readiness errors. Generation does not upload or schedule. See
[service contracts](docs/SERVICE.md); existing extension/studio/upload commands are unchanged.

For opt-in Shorts-only AI video clip generation with Google AI Pro / Google Flow, see
[Google Flow Shorts](docs/GOOGLE-FLOW-SHORTS.md).
