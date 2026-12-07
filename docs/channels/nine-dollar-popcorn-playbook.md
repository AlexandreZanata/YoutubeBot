# Nine Dollar Popcorn — creative playbook

> **Retired on 2026-12-07.** The owner converted this channel into
> [Story & Prayer](story-and-prayer.md). No pricing video is produced or uploaded any more;
> this page stays as the reference for the storyboard kit.

How a Nine Dollar Popcorn video is written, cut, scored and checked. These are house rules for
agents: apply them as written and report when one cannot be met. The numbers here are the
channel's own targets, chosen to start with and to be revised from its own analytics; none is a
YouTube guarantee.

## 1. The promise of every video

One everyday price. One question. One answer the viewer can repeat to a friend. If the answer
cannot be said in two sentences, the topic is too wide: narrow it before writing.

## 2. The first 30 seconds

The opening decides whether the rest is watched, so it is written first and rewritten last.

| Time | What happens | Rule |
| --- | --- | --- |
| 0:00 to 0:03 | The object and its price are on screen and spoken | No logo, no greeting, no "in this video" |
| 0:03 to 0:10 | The obvious explanation, then why it is wrong | One sentence each |
| 0:10 to 0:20 | The real question, stated plainly | Shown as a `statement` scene |
| 0:20 to 0:30 | A promise of the three layers, without revealing them | Ends on an open loop |

Hook formula: **[thing you buy] costs [price]. [The obvious reason] is not why.**

- "This bucket of popcorn costs nine dollars. The corn is the cheapest thing in the room."
- "This printer cost less than the ink inside it. That is not a mistake."

The audio logo (`logo_sting`) and the channel name come after the question, never before it.

## 3. Structure

1. **Cold open and question** (0:00 to 0:30).
2. **Layer one: who earns.** Follow the money to whoever profits.
3. **Layer two: who loses.** The party that looks rich and is not.
4. **Layer three: the trick.** The mechanism nobody notices. This is the payoff: it comes last.
5. **The turn.** What changes the next time the viewer buys the thing.
6. **Close.** Two sentences and one related price worth questioning. No goodbye, no begging.

Each layer ends with a question that the next layer answers. Near one third and two thirds of
the runtime, one sentence reminds the viewer what is still coming ("And none of that explains
the strangest part").

## 4. Holding attention

- **Something changes on screen every 3 to 8 seconds.** No scene runs longer than 12 seconds
  (18 when it keeps revealing cued items); the validator rejects it.
- **One idea per scene.** If a sentence has two ideas, it is two sentences and two scenes.
- **Show the number when it is said.** The figure lands on the word, with its sound.
- **Pattern interrupt about every 60 to 90 seconds:** change the background family (stage to
  paper, or to stripes for a chapter), drop the music for one sentence, or use a full-screen
  `statement`. Never two interrupts in a row.
- **Open loops are paid off.** List every promise made in the script and check each is answered.
- **Never recap.** A sentence that repeats what was just shown is cut.
- **Specific beats general.** "A landlord", not "costs"; a named category, not "companies".

## 5. Writing the narration

- Speak to "you". Short sentences, at most about 28 words; concrete nouns; one number per
  sentence.
- Say the source in plain words the first time a figure matters.
- No rhetorical filler ("let's dive in", "here's the thing", "but wait").
- Describe companies fairly. No accusation of illegal conduct without a court or regulator
  finding in the ledger.
- Delivery lives in the `say` text of each sentence, since Gemini reads what is written:

| Want | Write |
| --- | --- |
| A pause before the key word | An ellipsis: "costs... nine dollars" |
| Weight on one word | Capitals on that word only: "It IS the business" |
| A beat between two halves | A comma or a full stop, not a dash |
| Suspense into the next scene | End the sentence early and raise `pause_after` to 0.6 to 0.9 |
| A list that lands item by item | One full stop per item: "Ingredients. Staff and rent. Everything else." |

`text` stays the clean sentence (it feeds captions and checks); only `say` carries the marks.
Default `pause_after` is 0.3 s; use 0.5 to 0.9 s before a reveal or a chapter.

## 6. Scene grammar

Choose the scene by what the sentence does:

| The sentence… | Scene | Background |
| --- | --- | --- |
| names the thing and its price | `hook_price` | `spotlight` |
| makes a claim or asks the question | `statement` | `stage` |
| opens a section | `chapter` | `stripes` |
| introduces a player or an object | `prop_hero` | `stage` or `spotlight` |
| breaks one price into parts | `price_split` | `ledger` |
| lists costs line by line | `receipt` | `ledger` |
| moves money between parties | `flow` | `stage` |
| sets two things against each other | `compare` | `stage` |
| delivers one decisive figure | `big_number` | `stage` |
| ends the video | `end_card` | `stage` |

- Never use the same scene type three times in a row.
- `big_number` with `"impact": true` (the boom) is used once per video, on the main reveal.
- A scene that shows a figure carries a `source` line and its `facts` ids.
- Colour keeps its meaning in every scene: red is what you pay, green is what somebody keeps,
  butter is the subject, blue is everyone else, steel is unknown.

## 7. Cuts and motion

- Scenes start a quarter of a second before the first word they illustrate (`scene_lead`).
- The house entrance is a short rise and fade (0.28 s); content pushes in by 3.5% over the
  scene so nothing is ever frozen. Use `"transition": "cut"` for a hard cut on a punchline.
- Elements arrive in the order they are spoken. Give every chart, list, flow, comparison and big
  number a `cue`, so each item lands a beat before the word that names it.
- Props enter with a small overshoot and then float slightly; text slides or is typed.
- No spinning, no bouncing loops, no lens flares, no stock transitions.

## 8. Sound

Every sound is in the library and has one job. Automatic effects already follow each scene's
animation; add an explicit `sfx` cue only for something the scene does not cover.

| Moment | Sound |
| --- | --- |
| A prop appears | `pop_1` to `pop_3` |
| A price lands | `cash_register` |
| A number counts up | `count_up_1s` / `count_up_2s` |
| A list item appears | `note_1` to `note_5`, `tick` |
| A receipt enters | `receipt_print`, then `stamp` on the total |
| A new chapter | `whoosh_long`, `stamp` |
| The one big reveal | `riser` into `boom` |
| Right / wrong | `ding` / `buzz` |
| The channel signs in | `logo_sting` |

- At most one effect per second on average; silence is also a sound.
- Music: `counting_house` under explanation, `fine_print` while the catch is uncovered,
  `payday` for the payoff and the turn, `closing_time` under the end card. One bed at a time,
  changed only at a chapter. Drop the bed entirely for the single most important sentence.
- Mix: the voice gets one static gain toward -16 LUFS with its peaks kept under -1.5 dBFS; the
  bed sits 15 dB down and ducks further under the voice; effects sit 13 dB down. The voice is
  never compressed or limited.

## 9. Title and thumbnail

- Thumbnail: one object, one price, at most three words, on the dark stage with red rails. The
  bottom-right corner stays empty for the duration badge. It must read at 320 pixels wide.
- The thumbnail and the title never say the same words. The thumbnail asks; the title explains.
- Titles follow the three shapes in the profile. No capitals for emphasis, no emoji.
- Never promise in the thumbnail what the video does not deliver in the first 30 seconds.

## 10. Shorts

A Short is the strongest 35 to 50 seconds of the long video: usually the hook plus the trick.
It stands alone, its last sentence leads back into its first, and it shows no figure the long
video lacks. Rendered with `--tall`; the long video is set as its Related video.

## 11. Checklist before hand-off

- [ ] The price and the "obvious answer is wrong" claim are in the first 10 seconds.
- [ ] The question is on screen by 0:30.
- [ ] Every open loop is answered; the trick comes last.
- [ ] No scene over 12 seconds; no scene type three times in a row.
- [ ] Every on-screen figure has a source bar and a ledger id; `validate --facts` passes.
- [ ] Every spoken figure is in the ledger with the same value.
- [ ] No advice, no accusation, no real logo or trade dress.
- [ ] One `boom` at most; at most one effect per second on average.
- [ ] Loudness between -19 and -15 LUFS, peak below -1 dBFS.
- [ ] Thumbnail reads at 320 pixels; three words or fewer; title at most 70 characters.

## 12. Learning from the numbers

After each video has a week of data, read in Studio and write the answers to
`.local/ytbot/channels/nine-dollar-popcorn/learning.md`:

| Signal | What it points to | What to change next |
| --- | --- | --- |
| Many impressions, low click-through | Thumbnail or title | Change the object or the three words; keep the topic |
| Sharp drop in the first 30 seconds | The hook | Put the price earlier; cut the obvious explanation shorter |
| Steady decline, no cliff | Pacing | Shorten sentences; add an interrupt where the slope starts |
| A cliff at one timestamp | That scene | Note its type and length; avoid the pattern |
| A bump where people rewatch | A strong reveal | Use that scene shape as the next video's hook |

Change one thing at a time between videos so the cause is readable. Do not re-upload or re-cut
a published video to chase a metric.

## 13. Never

- Never show or say a figure that is not in the ledger.
- Never let an image model draw text, numbers, charts or receipts.
- Never use a real company's logo, packaging or mascot.
- Never give investment, tax, legal or personal financial advice.
- Never publish a still image with subtitles as a long video for this channel.
- Never speed up, pitch-shift, compress or limit the narration.
