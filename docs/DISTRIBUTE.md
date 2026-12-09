# Intelligent distribution

"Distribuição inteligente" or simply "distribui" is the bot mode that decides, on its own,
where a block of new videos should be produced. The owner never has to pick the channels.

## What it does

1. Audits every registered channel and reads the **date of its last scheduled video**.
2. Gives the next video to the channel whose queue ends earliest (an empty queue comes first).
3. Advances that channel's end date using its own slot hours and `interval_days`.
4. Repeats until the requested count is allocated, so the channels that would run out first
   are extended before a channel with a long queue receives anything.
5. Runs one batch per batch channel under the concurrency limit, each with its own upload profile.
   Channels with their own long-form pipeline (documentary, Story & Prayer) are allocated like
   the others and logged with their pipeline command; they are never batch-run (see Audit).

The allocation is a water fill by queue end date, not just by count: two channels with the
same number of videos can end weeks apart, and the earlier one is served first. A channel with
a long queue can receive zero. That is intentional.

## Command

```bash
python3 -m tools.ytbot distribute --count 20
python3 -m tools.ytbot distribute --count 20 --dry-run
python3 -m tools.ytbot distribute --count 20 --skip-comment-replies
```

`--dry-run` prints the audit and the plan without generating anything.
`--skip-comment-replies` skips the Studio inbox pass and passes the same flag to each
channel's `run` command. Use it for a production-only run, or run `comments` separately.

## Audit

`distribute.last_scheduled` reads the channel's `runs/*/upload.json` records and returns the
latest slot whose `scheduled` flag is true and whose date is still in the future.
`distribute.audit_dates` builds that map for every long-form channel and
`distribute.allocate_by_date` water-fills by that date. The audit is cheap and runs before any
browser opens.

Every registered channel enters the audit and the allocation (owner decision 2026-12-09:
"distribui" covers **all** channels), including the documentary channels
(`channels.DOCUMENTARY_CHANNELS`, Sepia Atlas and Bathylora) and Story & Prayer
(`channels.STORYBOARD_CHANNELS`, registry slug `nine-dollar-popcorn`). Production stays
separate for those: `batch` refuses them, so distribute logs their allocation and the exact
own-pipeline command instead of batch-running them — the documentary pipeline
(`documentary init|collect|audit|narrate|render|qc`, real archival/oceanographic photos,
human-audited scenes) and the [Story & Prayer episode pipeline](channels/story-and-prayer-pipeline.md)
(Scripture ledger first). `distribute-shorts` still skips the storyboard channels, whose
Shorts are cut from each long video.

The plan is printed before the first batch:

```text
[distribute] future scheduled: {'zaflas': 4, 'fallem-prince': 70, 'infinite-random-worlds': 0, ...}
[distribute] queue ends: reflection=2026-12-04 21:00, whispers-from-heaven=2026-12-04 22:00, ...
[distribute] plan: {'reflection': 5, 'whispers-from-heaven': 5, 'fallem-prince': 0, ...}
```

## Channel isolation

Each channel keeps its own rules and the distribution never mixes them:

- prompts, language, article length, narration and thumbnail style come from the channel
  profile in `tools/ytbot/channels.py`;
- the background comes from the channel profile;
- the upload account comes from the binding saved in the accounts store;
- the schedule uses the channel's own slot hours and its `interval_days` cadence
  (Vocal Pages publishes every two days, for example).

The distribution only decides the quantity per channel. Everything else is the channel's
existing pipeline.

## Slots

Each per-channel batch runs the normal `run` command without a start date, so the slots come
from the channel's last scheduled uploads. A channel that already has videos in the future
continues after them; it never overlaps or reuses a slot.

## Concurrency

Two channels are produced at the same time by default (`--concurrency 2`, `1` restores the
fully sequential plan). Isolation is preserved:

- each channel batch keeps its own `channel_lock` and its own upload-profile lock;
- the shared legacy generation browser is bounded by generation slot locks
  (`YTBOT_GENERATION_SLOTS`, default 2). A queued batch checks for a free slot every
  quarter second while all slots are occupied;
- a long batch with a separate named upload profile releases its legacy generation
  slot after assets and the Community check. Its upload profile and channel locks
  cover Studio uploads and scheduling. Batches that upload in the legacy profile
  hold their generation slot through scheduling;
- hidden Chrome and Xvfb startup is serialized across production processes. Once the
  browser is ready, other batches can reuse it;
- parallel channel starts are at least 30 seconds apart so hidden Chrome and ChatGPT
  can initialize. A worker reaching the queue after that interval starts immediately;
- each channel's full output goes to `.local/ytbot/distribute-<channel>.log`, and the plan
  log carries one `exit=` line per channel.

## Failures

A failing channel does not stop the plan. The batch is recorded, the next channel runs, and
the command exits non-zero with the failed channels at the end. Uncertain uploads keep the
normal fencing: never re-upload a video that already has an `upload.json` video ID.

## When the owner says "distribui"

Run the audit first, state the plan, then run it. No confirmation is needed unless the plan
would touch a fenced operation: a paused Fallem batch, an account without a verified channel
binding, or a channel the owner explicitly paused.
