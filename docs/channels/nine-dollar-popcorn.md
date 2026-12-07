# Nine Dollar Popcorn

> **Retired on 2026-12-07.** The owner converted this channel into
> [Story & Prayer](story-and-prayer.md). No pricing video is produced or uploaded any more;
> this page stays as the reference for the storyboard kit.

`@NineDollarPopcorn` · `UC66uwKFxDZX6iSTHucYW0QQ` · slug `nine-dollar-popcorn` · English only
(American English). Slogan: **"Everything has a price. Here's who sets it."**

One everyday thing per video, and the hidden economics behind its price: who sets it, who keeps
the money, and the trick almost nobody notices. The channel is built to earn from long-form
advertising with content that is fully produced by AI agents, so its quality bar is higher than
a still image with subtitles: every video is a scene-by-scene storyboard.

Read in this order: this profile, then the [production pipeline](nine-dollar-popcorn-pipeline.md),
the [creative playbook](nine-dollar-popcorn-playbook.md) and the
[storyboard and library contract](nine-dollar-popcorn-storyboard.md).

## Positioning

- **Subject:** physical, familiar purchases with a pricing puzzle (movie popcorn, printer ink,
  airline cards, mattresses, concert tickets). Never investing, crypto, politics or medicine.
- **Promise:** the viewer leaves able to explain one price to a friend.
- **Voice:** a calm investigator speaking to one person as "you". Curious, never outraged.
- **Boundary:** business models and pricing only. Never investment, tax, legal or personal
  financial advice, and never a recommendation to buy or sell anything.
- **Every figure is sourced.** A number, date, price or company claim exists on screen or in the
  narration only if it is in the episode's fact ledger with a public source. No exceptions.

## Schedule profile

Audience: adults in the United States who watch explainers in the evening, mostly on TV and
desktop, where long-form advertising pays best.

| Slot (America/Cuiaba) | US Eastern | Why |
| --- | --- | --- |
| Long video, 21:00, every 2 days | 20:00 | After dinner, before the late-night drop |
| Short, 12:00 | 11:00 | Lunch-break phone session; each Short points to its long video |

`slots=(21,)`, `interval_days=2`. The cadence is a ceiling, not a quota: an episode without a
complete fact ledger is not published.

## Video format

- **Long video:** 12 to 18 minutes, 1,900 to 2,900 words, 1920x1080 at 30 fps. At least 8 minutes
  so mid-roll advertising is available. Duration is a target, not a gate.
- **Structure:** cold open, the question by 0:30, three layers (who earns, who loses, the trick),
  the turn, a two-sentence close. Details in the [playbook](nine-dollar-popcorn-playbook.md).
- **Picture:** Receipt Noir scenes rendered by `scripts/nine_dollar_popcorn/render_storyboard.py`.
  No stock footage, no still-image slideshow, no AI video.
- **Sound:** narration, one music bed at a time under it, and effects tied to what moves on
  screen. Every sound is synthesized by `build_audio.py`; nothing is downloaded or licensed.

## Visual identity — Receipt Noir

The lock is `tools/ytbot/prompts/nine_dollar_popcorn/identity.txt`. In short:

- A near-black stage, flat cut-paper vector props, cream receipt paper, monospaced prices.
- Palette: Ink `#0F1113`, Cream `#F3E9D2`, Butter `#F5C542`, Ticket Red `#C8322B`, Ledger Green
  `#2FA36B`, Blue `#4A8FC7`, Steel `#8A93A0`, Kraft `#D2A869`.
- **Colour has meaning:** red is what you pay, green is what somebody keeps, butter is the thing
  being explained, blue is everyone else, steel is unknown.
- Type: Fira Sans Compressed Heavy (headlines), Fira Sans Medium (captions), Fira Mono (numbers).
- Symbol: the striped popcorn bucket with the round `$9` badge.
- **All text and numbers are drawn by code.** An image model may draw a text-free prop in this
  style when the library lacks one; it never draws a number, a label, a chart or a receipt.

The published channel art (banner, photo, watermark) is built by
`.local/ytbot/branding/nine-dollar-popcorn/build.py`.

## Thumbnails and titles

One object, one price, at most three words. Built by code, never by an image model:

```bash
python3 scripts/nine_dollar_popcorn/render_storyboard.py thumbnail --prop popcorn_plain \
  --price '$9' --words "WHY SO MUCH" --out thumbnail.png
```

Titles use one of three shapes, with the everyday thing in the first five words and at most 70
characters: "Why [thing] Costs [price / So Much]", "How [business] Actually Makes Money",
"The [industry] Business Is Not What You Think". A number appears only if the ledger has it.

## Metadata

`tools/ytbot/prompts/nine_dollar_popcorn/metadata.txt` returns three title options, one
description paragraph, the fixed line "Nine Dollar Popcorn explains business models and pricing.
It is not financial advice.", the hashtags and 12 to 18 tags. Add the source list and chapter
timestamps to the description by hand from `facts.json` and the storyboard. Not made for kids.
Mark altered or synthetic content in Studio only when a scene could be mistaken for real footage;
the flat illustrated style normally does not require it.

## Narration

Sentence by sentence with Gemini read-aloud, in parallel tabs
(`scripts/nine_dollar_popcorn/narrate_gemini.py`), shared between the owner's two Gemini sessions
(the `vocal` bot profile and the Shorts engine's `google-flow` profile) at a gentle pace, with the
same approved voice on both. Each sentence is its own take with its own
delivery and pause, and the scene timing is taken from those takes. The owner approved this
voice and format on 2026-11-30 after the first test
([measurements](nine-dollar-popcorn-pipeline.md#narration-notes)); keep the same voice until the
owner asks. The voice is never time-stretched, pitch-shifted, compressed or limited.

## Shorts

A Short is a cut of the long video's strongest 35 to 50 seconds, rendered with `--tall`, and it
points to that long video in Studio's Related video field. `distribute-shorts` skips this
channel on purpose: an automatically written fact Short would carry unsourced numbers.
`faith-shorts --channel nine-dollar-popcorn` still works when called explicitly.

## Accounts

The channel is a brand channel in the same Google account as Infinite Random Worlds and is bound
to the shared upload profile `infinite`. `account.ensure_channel` switches between the two;
never sign out. Generation stays in `legacy` (ChatGPT) and the Google Flow profile (Gemini).

## Status

- 2026-11-30: channel created by the owner; banner, photo, description and watermark published.
- 2026-11-30: bot profile, prompts, art library (72 props), sound library (32 effects, 4 music
  beds), storyboard renderer and sentence-by-sentence narration added. A 59-second style test
  with placeholder numbers was rendered for the owner; no episode has been produced or uploaded.
- 2026-11-30: episode 1, "Why Movie Popcorn Costs Almost as Much as the Ticket" (9:16, 98 scenes,
  40 sourced facts), uploaded and scheduled for 2026-11-30 21:00 at the owner's request, with
  tags and end screen. Its custom thumbnail waits for the channel's one-time YouTube
  verification by the owner.
- An episode is uploaded only after the owner asks for it.

## Strict production path

Long videos are produced only by the [pipeline](nine-dollar-popcorn-pipeline.md). `run` and
`batch` refuse this channel and `distribute` skips it (`channels.STORYBOARD_CHANNELS`), because
the batch path would publish a still image with subtitles.
