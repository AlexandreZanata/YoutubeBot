# Nine Dollar Popcorn — storyboard and library contract

> **Retired on 2026-12-07.** The owner converted this channel into
> [Story & Prayer](story-and-prayer.md). No pricing video is produced or uploaded any more;
> this page stays as the reference for the storyboard kit.

The file formats an agent writes for an episode, the scene types the renderer understands and
the catalogue of the art and sound library. The kit is `scripts/nine_dollar_popcorn/`; the built
library is private, reproducible state under `.local/ytbot/library/nine-dollar-popcorn/`.

| File | Written by | Purpose |
| --- | --- | --- |
| `facts.json` | agent | The fact ledger: every figure and its source |
| `episode.json` | agent | Recommended single source: scenes in order, each with its sentences; `build_episode.py` derives the next two files |
| `narration.json` | agent | The script as sentences, with delivery and pauses |
| `voice/<id>.wav`, `narration.wav`, `timeline.json` | `narrate_gemini.py` | One take per sentence, the joined track and exact times |
| `storyboard.json` | agent | The scenes, each tied to the sentences it covers |
| `video.mp4`, `thumbnail.png` | `render_storyboard.py` | The deliverables |
| `metadata.json`, `upload.json` | agent, `upload_run.py` | Title, description and tags; the upload and schedule record |

## narration.json

```json
{
  "lead_in": 0.35,
  "pause": 0.3,
  "tail": 0.6,
  "sentences": [
    {"id": "s01", "text": "This bucket of popcorn costs nine dollars.",
     "say": "This bucket of popcorn... costs NINE dollars.", "pause_after": 0.45}
  ]
}
```

- `id`: unique, in reading order (`s01`, `s02`, …).
- `text`: the clean sentence. `say` (optional): the same words with delivery marks; when absent,
  `text` is spoken.
- `pause_after`: silence after the take in seconds; falls back to the top-level `pause`.
- `lead_in` and `tail`: silence before the first and after the last sentence.

`timeline.json` is generated: `{"duration": 59.458, "sentences": [{"id", "start", "end", "text"}]}`.

## storyboard.json

```json
{
  "title": "Why Movie Popcorn Costs $9",
  "tall_title": "Why popcorn costs $9",
  "fps": 30,
  "narration": "narration.wav",
  "timeline": "timeline.json",
  "music": [{"bed": "counting_house", "start": 0, "end": 120}],
  "scenes": [
    {"id": "hook", "type": "hook_price", "sentences": ["s01", "s02"], "prop": "popcorn_plain",
     "price": "$9.00", "kicker": "WHY DOES THIS COST", "facts": ["f01"],
     "source": "Company annual report, 2025"}
  ]
}
```

In `episode.json` a scene carries `"say": [...]` instead of `sentences`: each item is a sentence
string or `{"text", "say", "pause"}`, and `build_episode.py` numbers them `s001`, `s002`, ….

Top level: `narration` and `timeline` are paths beside the storyboard; `music` cues take `bed`,
`start`, `end` (seconds) or `from`, `to` (scene ids) and optional `gain_db`; `scene_lead` (default 0.25 s) is how early a scene starts
before its first sentence.

Every scene:

| Key | Meaning |
| --- | --- |
| `type` | One of the scene types below |
| `sentences` | Sentence ids the scene covers; its start and end come from the timeline. A scene without sentences follows the previous one for `hold` seconds (default 4) |
| `start`, `end` | Explicit seconds instead of `sentences` (storyboards without narration) |
| `background` | `stage`, `ledger`, `stripes`, `paper` or `spotlight`; each type has a default |
| `source` | Text for the bottom source bar. Required when the scene shows a figure |
| `facts` | Ledger ids behind the figures; checked by `validate --facts` |
| `sfx` | Extra cues: `[{"at": 1.2, "name": "riser", "gain_db": -12}]`, `at` in seconds from the scene start |
| `auto_sfx` | `false` silences the scene's automatic effects |
| `cue` | Pins the scene's items to the voice, one entry per item: a sentence index within the scene, `[index, seconds]` or `[index, "word"]` (the item appears a beat before that word is spoken) |
| `transition` | `"cut"` for a hard cut instead of the house rise-and-fade |

### Scene types

| Type | Required | Optional | Automatic sound |
| --- | --- | --- | --- |
| `hook_price` | `prop`, `price` | `kicker`, `question` | pop, whoosh, cash register |
| `statement` | `text` (wrap emphasis in `*asterisks*`) | `size`, `reveal` (seconds over which the words appear) | one key click per word |
| `chapter` | `title` | `number` | long whoosh, stamp |
| `prop_hero` | `prop` | `headline`, `caption` | pop, tick |
| `price_split` | `parts`: `[{"label", "value", "color"}]` | `title`, `total`, `format` (default `"${:.2f}"`), `verdict`, `first_at`, `step` | paper swish, one note per part, ding |
| `receipt` | `rows`: `[["label", "price"]]` | `title`, `total`: `["TOTAL", "$22.50"]`, `headline`, `prop` | receipt print, tick per row, stamp |
| `flow` | `nodes`: `[{"prop", "label"}]` (2 to 4) | `title`, `amounts` (text over each arrow), `verdict` | pop per node, whoosh and coin per arrow |
| `compare` | `left`, `right`: `{"prop", "label", "value", "color", "note"}` | `title` | two pops, stamp, count-up |
| `big_number` | `value` (for example `"85%"`, `"$1,200"`) | `kicker`, `caption`, `color`, `impact` | count-up, then stamp or boom |
| `end_card` | — | `hold` | long whoosh |
| `quote` | `text` | `attribution` | paper swish, stamp |
| `bars` | `rows`: `[{"label", "value", "display", "color"}]` | `title`, `max`, `verdict`, `first_at`, `step` | paper swish, one note per row |
| `timeline` | `points`: `[{"label", "text", "prop"}]` (3 to 5) | `title`, `first_at`, `step` | one pop per point |
| `list` | `items` (up to 5 strings) | `title`, `prop`, `first_at`, `step` | one note per item |

What a `cue` drives, by type: the parts of `price_split`, the rows of `bars`, the points of
`timeline`, the items of `list`, the nodes of `flow`, the count-up of `big_number`, the price tag
of `hook_price` (a second cue starts its typed question) and, for `compare`, the left value, the
right value and optionally the left and right notes (`"both_early": true` shows both props at the
start). Without a cue, items spread evenly or follow `first_at` and `step`. When a cue lands in the
last third of a scene's final sentence, `build_episode.py` holds the picture for 0.9 s after it.

While a chapter runs, its number and title stay in the top-left corner.

Numbers written as text (`"$9.00"`, `"85%"`, `"$1,200"`) count up from zero and keep their
prefix, suffix, decimals and thousands separator. Colours are palette names: `butter`, `red`,
`green`, `blue`, `steel`, `cream`.

`validate` rejects unknown types, props, backgrounds, sounds and beds, a gap between scenes, a
scene over 12 seconds (18 for a scene that keeps revealing cued items) and, with `--facts`, a
numeric scene without sourced fact ids.

Limits today: scenes are composed for 16:9; `--tall` frames the same picture in a 1080x1920
canvas with the brand mark and `tall_title` above it. Captions are not burned in. Rendering is
single-process, about 1.5 times faster than real time.

## Art library

79 props (1024 px PNG and SVG), 5 backgrounds in two orientations and 6 cards. Contact sheets
are in `art/sheets/`; `art/manifest.json` gives the meaning of every item.

| Category | Props |
| --- | --- |
| brand | `collectible_bucket`, `popcorn`, `popcorn_plain` |
| money | `bank`, `cash_stack`, `coin`, `coin_stack`, `credit_card`, `dollar_bill`, `money_bag`, `piggy_bank`, `safe`, `wallet` |
| retail | `barcode`, `cash_register`, `coupon`, `price_tag`, `receipt`, `sale_badge`, `shopping_bag`, `shopping_cart`, `storefront` |
| supply | `airplane`, `box`, `cargo_ship`, `delivery_truck`, `factory`, `gear`, `globe`, `warehouse` |
| food | `burger`, `candy`, `cinema_screen`, `clapperboard`, `coffee_cup`, `film_reel`, `hot_dog`, `kernel_sack`, `projector`, `soda_cup`, `ticket` |
| everyday | `car`, `house`, `ink_cartridge`, `mattress`, `microphone`, `office_tower`, `printer`, `recliner`, `smartphone`, `suitcase`, `tv`, `water_bottle`, `wedding_cake` |
| people | `crowd`, `executive`, `person`, `worker` |
| symbol | `arrow`, `badge_check`, `badge_cross`, `badge_question`, `calendar`, `chart_down`, `chart_up`, `clock`, `crown`, `document`, `gift`, `key`, `lightbulb`, `lock`, `magnifier`, `megaphone`, `pie`, `scale`, `star`, `target`, `warning` |

Backgrounds: `stage` (default), `ledger` (numbers and lists), `stripes` (cold open, chapters),
`paper` (pattern interrupt, quoted documents), `spotlight` (one object as the suspect).

Cards: `price_tag_blank`, `receipt_blank`, `lower_third`, `source_bar`, `end_card`,
`thumbnail_base`. The manifest records the text boxes of each.

## Sound library

32 effects and 4 looping music beds, 48 kHz stereo WAV, all synthesized by `build_audio.py` from
oscillators and noise. The channel owns them outright: no samples, no downloads, no licence, and
nothing for Content ID to match. `audio/manifest.json` gives the meaning of every sound.

| Group | Sounds |
| --- | --- |
| Appear | `pop_1`, `pop_2`, `pop_3`, `chirp_up`, `chirp_down`, `paper_swish` |
| Money | `cash_register`, `coin_clink`, `coin_drop`, `receipt_print`, `stamp` |
| Counting and lists | `tick`, `count_up_1s`, `count_up_2s`, `note_1` to `note_5`, `type_key_1` to `type_key_3` |
| Transitions | `whoosh_short`, `whoosh_long`, `riser` |
| Verdicts | `ding`, `buzz`, `boom`, `heartbeat` |
| Stingers | `sting_question`, `sting_reveal`, `logo_sting` |

| Bed | Tempo and key | Use |
| --- | --- | --- |
| `counting_house` | 100 BPM, A minor, 38.4 s loop | Default under explanation |
| `fine_print` | 84 BPM, D minor, 34.3 s loop | While the catch is uncovered |
| `payday` | 112 BPM, C major, 34.3 s loop | The payoff and the turn |
| `closing_time` | 92 BPM, F major, 20.9 s loop | Under the end card |

The beds are functional synthesized loops, checked for level, spectrum and seamless looping, not
produced music. Replace or extend them by editing `BEDS`; an outside track may be added only
with a licence that allows monetized use, recorded beside the file.

## Adding to the library

The library grows with the videos. Add what an episode needs, then rebuild.

**A prop.** Write one function in `props_money.py` or `props_everyday.py`:

```python
@prop("gas_pump", "everyday", "Fuel pump. Gas prices, taxes at the pump, station margins.")
def gas_pump() -> str:
    return rect(156, 96, 200, 340, RED, 20) + rect(186, 126, 140, 90, INK, 10) + circ(256, 300, 30, CREAM)
```

Rules: a 512x512 box, front view, the kit's palette constants only, one base colour and one
darker shade per part, rounded corners, no outlines, no gradients, no real brand. Run
`build_art.py` and look at the contact sheet before using it.

**A prop from an image model**, when a shape is too complex to draw by hand: use the permanent
prompt in `prompts/nine_dollar_popcorn/identity.txt`, remove the background and save a 1024 px
PNG as `art/props/<name>.png` with a one-line `<name>.txt` saying what it means; `build_art.py`
then lists it in the manifest under `extra`. It must contain no text or numbers and it must sit
beside the vector props without looking foreign.

**A sound.** Add an entry to `EFFECTS` in `build_audio.py` with its meaning and a builder made
of the helpers there (`sweep`, `noise`, `band`, `decay`, `reverb`), then run it and check the
length, peak and spectrum.

**A scene type.** Add `draw_<type>` and `sfx_<type>` to `render_storyboard.py`, register them in
`SCENES` with their required keys, render a frame, and document the type in the table above.
