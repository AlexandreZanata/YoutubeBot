# Upload recovery

Every upload uses bounded waits and `[upload]`, `[details]` and `[schedule]` logs. A wait
that would previously last 30 minutes must end with a clear `UploadBlocked`, a recorded
draft (video ID and slot) or a verified success. Never re-upload a video that already has
an `upload.json` video ID; schedule the existing draft.

Immediately before the file is handed to Studio, the bot writes a private
`upload-attempt.json` with the channel, title and attempt time. If the run loses its
connection before recording the video ID, reconcile the existing Studio draft by
title and attempt time. An existing attempt with no `upload.json` blocks a new transfer.
The attempt record stays with the run, including after successful scheduling. The bot
verifies the exact Studio channel before opening the upload dialog. A failure while
opening Studio or preparing the staged file leaves the run eligible for a retry.

## Production editions

Run `python3 -m tools.ytbot produce --id <edition> --long 10 --shorts 10`.
The planner stores the selected topics and slots under `.local/ytbot/production/<edition>`.
It draws from channel queues, fills any long-form topic shortage through the existing
signed-in topic workflow, and prioritizes channels whose local future schedule ends first.
Before mutation, the workers verify the Studio channel and check its live schedule.
Each worker uses the existing channel policies and upload profile. Mixed editions run up to
two channels in parallel. Documentary-only editions admit up to four episodes so narration
can overlap rendering. The shared browser slot, documentary render lock and Studio channel
lock still serialize the resources each stage needs.

The same command with just `--id <edition>` resumes the saved work after an interruption.
`--status` reads JSON with each item's last stage, attempt count, retry time and Studio ID.
Stage or Studio-check failures get two automatic retries per invocation, separated by
30 and 60 seconds. Each retry uses the existing assets and a saved Studio ID. Upload receipts
use atomic writes. A second coordinator cannot take over a live edition. If the coordinator
exits, a replacement waits for any surviving worker for that edition.

The edition continues with independent items when an item reaches `login_required`,
`uncertain_upload`, `slot_conflict`, `waiting_input` or `quality_control`. Read the
private per-item log for diagnosis. For a real session expiration, finish sign-in in the
visible browser and close its window before resuming. An upload attempt without a verified
video ID requires Studio reconciliation by title and attempt time. Keep the attempt record.
The edition exits nonzero until all planned items are confirmed in Studio.

Add each prepared archival episode with `--documentary <bathylora|sepia-atlas>/<run>`.
Supply the researched scenes or source records, English `article.txt`, topic and
metadata in the canonical run directory. Optional `production-cover.json` accepts
`photo` (three-digit verified photo ID), `title` and `template`. Omit the photo to
use the first verified source. The worker calls the documentary collection, audit, Cove
narration, render and QC steps, then schedules the existing episode through Studio.
It requires a previously public episode on the channel to protect the private pilot.
Changes to audited render inputs require review before scheduling an older render.

For an isolated Git checkout on the same machine, set `YTBOT_WORKSPACE` to the installed
workspace path. The edition uses that installation's browser identity, media and saved state,
and runs the checkout's code and prompts.

## Preflight

`upload_guard.preflight` checks before touching Studio:

- `video.mp4` exists and is nonempty.
- `metadata.json` has a title and description.
- `thumbnail.png` exists and is a valid image of at least 640x360.

A missing item blocks the upload with the action: render the topic, regenerate metadata or
retry the Codex thumbnail.

## Catalog

| Symptom | Detection | Automatic action | If it persists |
| --- | --- | --- | --- |
| Studio asks for login | `Fazer login` / `Sign in` in the page | `UploadBlocked`; sign in to the bot profile | Do not retry; refresh the session |
| Channel chooser or wrong channel | `Selecione um canal` / `Select a channel`, or channel ID mismatch | `ensure_channel` selects the profile; `page_blocked` stops | Select the channel once and rerun |
| Page blank or Create/Upload missing | goto timeout or missing button | Retry the page once; log the URL | Stop; check Studio/session/layout |
| Upload dialog does not open | no `#textbox`/draft dialog after `Editar rascunho` | Reopen the edit page or `?d=ud`; if a video ID exists, schedule it | Do not upload a second copy; report the ID |
| Upload stuck | no `Envio concluído` for 15 minutes | Log every 60s; `UploadBlocked` | Check connection/Studio; record any ID |
| Upload dialog closes during transfer | The previously visible wizard is absent from the page for three consecutive polls before a completion message | Report uncertainty and retain `upload-attempt.json` | Find the existing Studio draft before any retry |
| Video ID missing | edit URL and share link both lack an ID | Poll both for 90 seconds; log the page URL | Open Studio content and find the draft |
| Title becomes the filename | edit-page title differs after reload | `video_details` reapplies title/description and verifies | Block; fix in Studio manually |
| Details or Related video verification stalls after Save | editor navigation reaches the video but a secondary page asset holds the full load event | Reopen through DOM readiness and check the saved fields | Verify the existing ID in Studio |
| Details do not persist on a draft | title/description revert on the edit page | schedule first, then re-apply the details on the scheduled video | Never edit a draft inline; the wizard is the only editable surface |
| Scheduled video keeps the upload file name as its title (`upload <run> <32 hex>`) | Studio names a draft after the staged file; the run stopped between the schedule and the edit after it (Story & Prayer `JjCZ1CpHWys`, public on 2026-12-14) | `youtube.title_before_schedule` puts the real title in the dialog before the schedule click and refuses to schedule a file name; the receipt says `detailsApplied: false` from the upload until Studio shows the title; every `faith-shorts` run first finishes pending receipts (`details_repair.repair_pending`) | `python3 -m tools.ytbot repair-details --channel <slug> --dry-run`, then without `--dry-run`: it audits the live catalog and re-applies the run's own metadata to the existing video. Only public or scheduled videos are repaired; an unscheduled draft (often the leftover of an upload that was sent again) and a video with no local run are only listed for the owner |
| Draft scheduled without a custom thumbnail | a recovery used the upload dialog and skipped the details pass | `video_details.apply_thumbnail` on the edit page and save | Reapply before the slot; never schedule a recovered draft without it |
| Description empty | edit-page description empty | Same details pass | Block; regenerate metadata |
| Description starts with hashtags | generated browser output omits the description heading | Preserve the prose between the three title options and hashtags | Verify against the saved `metadata.txt` before uploading |
| SEO tags missing | Studio tag chips omit one or more requested tags | Accept documentary tag lists and comma-separated metadata, add the missing tags, and verify the chips after save | Retry details on the existing video ID |
| Thumbnail missing/invalid | preflight fails | Stop; retry the Codex thumbnail | Regenerate the run thumbnail |
| Thumbnail upload missing | no `studiothumbnail` 200 | Never save early; `UploadBlocked` | Retry the details pass |
| Thumbnail still default | editor shows a different image after save | Reapply and verify the image | Stop; do not schedule without it |
| Audience question rejected | `madeForKids` validation remains | Set both components + handler; verify | Leave the draft and report |
| Checks do not finish | Studio still reports check progress | Wait at most 5 minutes and leave the recorded draft | Verify the completed checks and schedule the existing video ID |
| Date picker changed | input absent, calendar present | `_set_date` supports both; verify the model | Block with the slot |
| Done button label changed | `Concluir`/`Done`/`Publish` | Accept the known labels; click via JS | Block; inspect the dialog |
| Video already scheduled | `scheduled_at` true | Return success; no dialog | None |
| False confirmation | one `scheduled_at` read fails | Three reads with delays | Do not open the dialog again blindly |
| End screen missing | Best for viewer/Subscribe absent | `verify_end_screen`; retry `add_end_screen`; a verification warning does not block scheduling | Fix during the final audit |
| Codex thumbnail empty path | image path empty/invalid | Preserve the fence; automatic retry once | Block the upload; no ChatGPT fallback |
| Codex login/model unavailable | Codex exits or no image tool | Stop; sign in/configure | Do not switch providers |
| Read aloud unavailable/audio timeout | article/audio stage error; often low disk or no capture entry | Wait up to 60 s for the button, retry once after 10 min without a capture, then fail the asset; no upload | Free disk, inspect the conversation, rerun the audio stage |
| Wrong account/channel | channel ID mismatch | `ensure_channel` stops | Sign in/select the channel |
| Schedule click not saved | after the click the dialog never shows the schedule summary; the draft stays `draft` | `_wait_for_schedule_ack` keeps the dialog open up to 120 s, sends one real mouse click after 25 s, and only then lets the caller close the page | The batch's schedule-only pass retries the draft once; then `schedule_manual`-style recovery by video ID |
| Drafts left unscheduled by the first pass | `upload.json` with `scheduled: false` after `_upload_phase` | `_heal_drafts`: one sequential schedule-only pass after 90 s; never uploads again | Report the video IDs; schedule the existing drafts |
| Unconfirmed attempt (`upload-attempt.json`, no `upload.json`) | Studio drafts view rows classified by `upload_reconcile.classify` | One complete draft with the title (or the staged `upload <topic>` name) becomes the receipt and the run resumes by video ID; only incomplete rows (`Resume upload`/`Cancel upload`, failed or abandoned processing) or no row sets the attempt aside as `upload-attempt.stale-*.json` and uploads again | Ambiguous rows, an unreadable page or an attempt younger than ten minutes keep the fence; report it |
| Browser accepts the debug connection but never answers (frozen Studio tab left by a crashed run) | `connect_over_cdp` timeout after 60 s | `runtime.connect_cdp` closes the bot's own leftover tabs (Studio first, then ChatGPT/Gemini/Flow tabs) when no other automation is attached, keeps one page open, and retries up to three times; the browser is never restarted and no account is signed out | Stop the jobs that use the profile; close the frozen tab by hand; never kill the browser |
| Subtitle recognition runs out of GPU memory (`faster-whisper ... CUDA failed ... out of memory`, then `short transcription produced no text`) | the narration model and other work share the 8 GB GPU | `ai_transcriber` retries once on the CPU (int8), slower but it finishes; other errors return no text as before | Free GPU memory or wait; the run resumes from the saved art and narration |
| Video render runs out of GPU memory (`CUDA_ERROR_OUT_OF_MEMORY`, `Error while opening encoder`, then `short render failed`) | the narration model and other work share the 8 GB GPU | `render_single_pass_video` renders again on the CPU (`libx264`, CRF 18) with the same filters, audio and timing | Free GPU memory; the run resumes from the saved art and narration |
| ZONOS server restarts or aborts | `urlopen` refused/reset on `/v2/generate` or `/v2/health` | Client waits 10, 20, 40, 60 and 90 s before `ZonosUnavailable`; a supervised unit restarts the server | Start the server; the asset stage resumes from the saved article |

## Rules

- Every wait is bounded; the bot never sleeps 30 minutes without a log.
- Verify before retrying; never retry an uncertain upload or schedule twice.
- If a video ID exists, schedule the existing draft; do not upload another file.
- An unconfirmed attempt is never cleared by guessing: `upload_reconcile` reads Studio's drafts view and only a
  clear answer (one complete draft, or no playable video) changes the fence. Stale or incomplete uploads that Studio
  leaves behind (`Resume upload` rows) are never deleted by the bot; deleting them is the owner's choice.
- A frozen tab never justifies restarting a bot browser or touching its profile data: `runtime.connect_cdp` only closes
  tabs, only the bot's own hosts, only while nothing else is attached to the debug port, and it never closes a
  sign-in page. Cookies and every signed-in account stay as they are. An attached job that hangs its own tab is
  left alone and reported.
- If checks are pending, leave the draft, record the video ID and slot, and report.
- A staged upload file name is never a title: `upload_guard.placeholder_title` recognizes it, the schedule
  dialog refuses it, and `detailsApplied: false` in `upload.json` means the title, description and tags are
  still owed to that video ID. Repairing them never uploads, schedules or publishes anything.
- The description carries the hashtags and `TAGS:` line; the SEO tags field may need a
  separate manual pass.
- A failed end-screen verification immediately after `add_end_screen` is a warning, not a
  schedule block; the final audit fixes it.
- Keep media, references and private logs out of Git.

## Disk space and media

The 15/11 audio timeouts happened because the root volume reached 100% while twelve
videos and upload copies were being written. The capture loop waited until its one hour
timeout because no download entry appeared.

The bot now checks free space before the batch, before audio, before render and inside the
audio wait loop. A low disk condition fails early with the available and required gigabytes
instead of waiting an hour. Batch guard: `max(2 GB, 0.32 GB per requested video)`; audio and
render stages require 0.8 GB; audio capture requires 0.5 GB before the click and 0.25 GB
while waiting. The upload file is hard-linked to `video.mp4`, with a copy fallback for a
different filesystem.

Large run media can stay on the larger `/data` volume. `.local/ytbot/runs` may be a symlink
to `/data/ytbot-runs`; the logical path and all records stay the same. Never delete recorded
run media to make space; move it to the larger volume or clear disposable browser/build
caches.

## Performance and reliability changes

- Details after the schedule (2026-12-14): a Short went public under its staged file name because the
  browser died between the schedule and the edit that follows it, and nothing recorded the debt. The
  receipt now carries `detailsApplied`, the dialog gets the real title before the schedule click, a file
  name is never scheduled, and `repair-details` plus the `faith-shorts` pre-step finish what a crash left.
- Articles and Read aloud use one tab per video; `--parallel N` caps the tabs.
- ChatGPT turned the custom GPT used for articles and scripts into a plugin on 2026-12-11: its URL
  now opens a plugin page with no message box, and every generation failed with "ChatGPT editor did
  not become visible". `chat.open_gpt` clicks the page's "Try in chat" button to reach a normal chat;
  every request already carries the complete channel prompt, so the plugin itself is not needed.
- Batch, audio, render and capture check free disk before writing; uploads use hard links.
- The "every video needs its own thumbnail" guard now needs two things to call a repeat: a matching
  16x16 brightness hash and an average difference under 12 grey levels at 32x32. The hash alone only
  records where the picture is lighter or darker, so different golden-hour farm photos (bright sky, dark
  field) collided and Zaflas Shorts were rejected for "reusing" a thumbnail (2026-12-14). Measured: different
  scenes differ by 22 to 41, a re-encoded or slightly cropped copy by under 2.
- Zaflas articles outside 26,000 to 34,000 characters are rewritten once; a still-long
  article fails before audio/render. This targets 4,000 to 4,800 words and prevents the
  observed 70 to 77 minute videos.
- Thumbnail style alternation is fallem-only. Other channels always use their single
  `thumbnail.txt`; a stale classic style falls back to dense.
- Codex metadata hashtags are trimmed before validation, so a leading space does not fail a
  complete metadata result.
- Read aloud waits up to 60 seconds for the button. If no captureHistory entry appears in 10
  minutes, it reloads the conversation and retries once; the whole capture is bounded to 30
  minutes. A click that enters playback without a download no longer blocks a tab for an hour.
- The capture monitor logs the extension badge, session capture count, complete-recording state,
  newest capture/download id and page Read aloud/audio state only when they change. It acts on
  the download state, not on a blind sleep.
- Codex topics are requested in chunks of at most 12, so batches above 12 loop\n  and an empty/invalid Codex thumbnail is retried once automatically.
- Upload waits are bounded and logged; title, description, tags, thumbnail and end screen
  are verified before scheduling. Tags are entered in the Studio chip field after
  "Mostrar mais" and checked after save.
- Scheduling confirms the slot first, opens the Programar block, supports the calendar,
  and retries the end screen verification; checks are bounded.
- Fallem prince uses two daily slots, 10:00 and 21:00 America/Cuiaba, since the
  2026-11-20 audience-tuned schedule; dated batches use `--start-date YYYY-MM-DD`.
- `python3 -m tools.ytbot reschedule --channel <slug>` moves already-scheduled future
  videos to the channel's current slots (same date, order kept, at most the channel
  frequency per day, at least 60 minutes ahead); it never uploads or regenerates.
- Speed without behavior change (owner decision 2026-11-20): assets stay one tab per
  video, renders share the GPU through `YTBOT_RENDER_JOBS` (default 2, NVENC fallback
  kept) and the upload phase pipelines up to 2 Studio tabs (`--upload-parallel`, 1 =
  sequential). Every upload keeps its own checks, verification and bounded waits.
  `distribute` produces two channels at once (`--concurrency`, default 2): channel and
  upload locks stay exclusive, and the shared legacy generation browser is bounded by
  `YTBOT_GENERATION_SLOTS` (default 2) instead of one exclusive profile lock.
- Every fix follows the branch/PR/CI rule and is documented here or in the README.
