# Story and Prayer — long-video format and improvement loop

For [Story & Prayer](channels/story-and-prayer.md) first, then Whispers From Heaven and the word
of reflection. Written for any agent that plans, produces or measures an episode.

**Status: proposal (owner request 2026-12-07). Not in production.** The batch pipeline keeps
running unchanged. Nothing here is published until the owner approves the pilot and the rule
changes listed in [Owner decisions](#12-owner-decisions-before-the-pilot).

## 1. The problem and the bet

Public numbers on 2026-12-07:

| Channel | Subscribers | Videos | Best long video | Best Short |
| --- | --- | --- | --- | --- |
| Whispers From Heaven | 150 | 172 | 87 views | 983 views |
| the word of reflection | 9.2K | 118 | 45 views | 922 views |

Long videos are one narration over a looping background, two per day per channel. Shorts reach
ten times more people. Waiting on God is the most viewed theme on both channels. Impressions,
click-through and retention are not public: Step 0 records them before anything changes.

The bet, to be tested and not assumed: fewer long videos, each one a day of a short series, with
a hook, a picture that follows the voice and a prayer people come back for, will earn more
watch time and send viewers to the product at `storyandprayer.com`. Every part of the bet is a
variable in the [improvement loop](#11-the-improvement-loop).

## 2. Hard rules

1. **Scripture is never invented.** Every reference and every quoted word is in `scripture.json`
   and matches the public-domain text (KJV or World English Bible) character for character.
   Imagined detail (weather, a gesture) is allowed in the narration and is never presented as
   something the Bible says.
2. **No promise, no fear, no urgency.** Never promise healing, money or an answered prayer.
   Never say that a person or a team will read or pray over a comment.
3. **Text on screen is drawn by code.** Image models never draw letters, verses or numbers.
4. **The narration is never time-stretched, pitch-shifted or compressed.** Calm comes from short
   sentences and chosen pauses. Loudness is one static gain toward -16 LUFS; the quiet, peaky
   ChatGPT Read aloud capture also gets a transparent peak limiter below -1.9 dBFS, only when the
   gain alone cannot reach -19 LUFS (`render_stills.narration_filter`).
5. **Never cut a sentence to work around a tool failure.** Get the missing take or image.
6. **English only**, American English, on both channels.
7. **One variable per season.** Never change two things between a season and its control.
8. **Never re-cut, re-narrate or re-upload a published video** to chase a metric or a duration.
9. **Never upload, schedule or publish without the owner's approval.** The owner approved the pilot
   format on 2026-12-07 and asked for episode 1 and its Short to be scheduled; every later episode
   is uploaded only when the owner asks for it.
10. **ChatGPT web Read aloud is the default narrator** (owner decision 2026-12-07, Cove, the
    legacy profile): the whole text in one pass, `narrate_chatgpt.py`. Gemini, sentence by
    sentence at its default pace, is the alternative. A robot check, sign-in page or first-use
    notice stops that profile and opens one visible window for the owner
    ([session contract](SESSION-CONTRACT.md)). Never mix the two voices inside one video.

## 3. The season

A season is **7 episodes on one theme**, one biblical person per day. Season 1 is
*The Waiting Season*.

- Every episode stands alone: most viewers arrive in the middle of a season.
- Day 1 is the best-known person; day 7 resolves the theme.
- Each episode is also one page of the printable devotional (`page.md`). Season 1 is the free
  7-day PDF; later seasons fill the paid book.
- One playlist per season, in day order.
- The title never carries the day number. The series is named in the first line of the
  description, in the playlist and once in the narration.

## 4. The episode

14 to 17 minutes, 2,350 to 2,850 words, 170 to 200 sentences. Duration is a target, not a gate.
The budgets assume the pace measured on Nine Dollar Popcorn episode 1; measure the first episode
and correct the word budget, never the audio.

| Segment | Time | Words | What happens |
| --- | --- | --- | --- |
| Cold open | 0:00 to 0:20 | 45 to 60 | The most tense moment of the story, present tense, one named person, one concrete image. Ends on the episode's question |
| Promise | 0:20 to 0:40 | 40 to 50 | Names the season and the day; says a prayer closes the episode |
| Story I: the person and the wound | 3 to 3.5 min | 520 to 620 | Who they are, what they lack, how long it has lasted |
| Story II: the long middle | 3.5 to 4 min | 620 to 740 | The waiting itself. Its middle carries the re-hook: one sentence about what the person cannot yet see |
| Story III: the turn | 3 to 3.5 min | 520 to 620 | What God does, told as the text tells it |
| For you tonight | about 2 min | 330 to 400 | Second person. One honest observation about the listener's own waiting. Ends on the comment question |
| The prayer | about 2 min | 230 to 300 | 18 to 24 short lines, one sentence each, ending in "Amen." |
| Blessing and tomorrow | 20 to 30 s | 50 to 70 | One-sentence blessing, the product line, tomorrow's person, then a 12-second hold for the end screen |

Writing rules:

- **No greeting, channel name or "in this video" before the question.** The season title card
  (3 to 4 seconds) comes after the cold open.
- **Scripture is paraphrased and referenced naturally**, as the channel profiles require. A
  quotation is one or two verses at most.
- **Hook formula:** *[Name] has [done the faithful thing] for [how long]. Tonight [the thing that
  breaks]. [Question the episode answers].*
- **Sentences of at most 24 words**, one idea each, speaking to "you" outside the story.
- **The comment question** is sincere and specific to the theme, for example "What are you
  waiting on God for? Write it below as your own prayer." Never "type Amen", never a reward.
- **The product line** is spoken once, after the prayer, in one sentence: "The page for today's
  story and prayer is free at story and prayer dot com."
- **Delivery lives in the `say` text**, as in the
  [Nine Dollar Popcorn playbook](channels/nine-dollar-popcorn-playbook.md) section 5: an ellipsis
  for a pause, a full stop for a beat. Capitals for emphasis are not used in prayer.
- **Pauses:** 0.45 s by default, 0.7 to 0.9 s before a turn, 0.9 to 1.4 s after each prayer line.

## 5. Picture

- A **scene** is one generated image in the channel's own style (Story & Prayer: Lamplight;
  Whispers: Sacred Brown Engraving; the word of reflection: cinematic golden-hour realism). It
  stays 25 to 50 seconds.
- Each scene is cut into two or three **shots**: framings of the same image (wide, hands or
  object, face), each 8 to 20 seconds with a slow push or drift. Nothing is ever frozen, and no
  shot runs over 25 seconds. About 20 to 28 images and 50 to 65 shots per episode.
- One **character sheet** per episode (age, face, clothing, one identifying object) is repeated
  word for word in every image prompt so the person stays the same.
- Scenes dissolve over 1.2 seconds; shots inside a scene cut or dissolve over 0.4 seconds. A shot
  starts a quarter of a second before the first word it illustrates.
- Code-drawn elements: the season title card, a small Scripture reference when a passage is
  cited, the prayer lines (each appears with its sentence, earlier lines dim) and the end card.
- The thumbnail follows each channel profile unchanged. It shows the person at the emotional
  peak, not the miracle.
- Music: none by default, as today. A bed under the prayer is a loop variable and needs audio the
  channel owns or a documented CC0 or public-domain recording.

## 6. Packaging

| Item | Rule |
| --- | --- |
| Title | The channel's proven shape, "Name: the human situation", at most 70 characters |
| Description | Line 1 names the season and day and carries the link; then 100 to 180 words; then chapters; hashtags and tags as in the channel profile |
| Chapters | From `timeline.json`: first at `0:00`, each at least 10 seconds, "The prayer" always its own chapter |
| Link | `https://storyandprayer.com/?utm_source=youtube&utm_medium=description&utm_campaign=<season>&utm_content=<channel>-<day>` |
| Pinned comment | The comment question and the same link with `utm_medium=comment` |
| Short | The cold open plus the turn, cut from the episode's own takes and images; the episode is its Related video |

## 7. Files

One folder per episode:
`.local/ytbot/channels/<slug>/story-prayer/<season>/<day>-<person>/`.

| File | Written by | Purpose |
| --- | --- | --- |
| `../season.json` | showrunner | Theme, the 7 briefs, the variable under test and its control |
| `brief.json` | showrunner | Person, passage, wound, question, turn, tomorrow's person |
| `scripture.json` | verifier | Ledger: reference, translation, exact text, `quoted` or `paraphrased` |
| `episode.json` | writer | Single source: scenes in order, each with its sentences, shots and image prompt |
| `narration.json`, `storyboard.json`, `article.txt` | `build_episode.py` | Derived; never edited by hand |
| `narration.aac`, `narration.wav`, `timeline.json`, `narrate-chatgpt.json` | `narrate_chatgpt.py` (default) | One ChatGPT Read aloud recording, each sentence's time from the spoken words, the seconds each phase took |
| `voice/<id>.wav`, `narration.wav`, `timeline.json` | `narrate_gemini.py` (alternative) | One take per sentence and exact times |
| `art/<scene>.png`, `art/manifest.json` | producer | Images with their prompts and dates |
| `video.mp4`, `thumbnail.png` | renderer | Deliverables |
| `metadata.json`, `pinned-comment.txt` | packager | Title, description with chapters, tags |
| `page.md` | writer | Devotional page: story in at most 350 words, the prayer, two journaling questions |
| `upload.json` | upload path | Video id and slot; never uploaded twice |
| `scorecard.json` | analyst | Metrics at 48 hours, 7 days and 28 days, and production minutes |

A scene in `episode.json`:

```json
{"id": "sc07", "segment": "story_2", "type": "scene",
 "art": "Hannah alone at the doorpost of the tabernacle at dusk, lips moving, no sound",
 "say": ["Year after year she goes up to Shiloh.",
         {"text": "And year after year she comes home the same.", "pause": 0.8}],
 "shots": [{"frame": "wide", "at": 0}, {"frame": "face", "at": 1}]}
```

`say` is the scene's sentences in order, in the shape `build_episode.py` already reads. A shot
starts at the sentence whose index is `at`. Scene types: `scene`, `title_card`, `scripture`
(`ref` must be a ledger id), `prayer` (its sentences are the lines on screen) and `end_card`
(`hold`).

## 8. Pipeline

`RUN` is the episode folder of section 7. `KIT=scripts/nine_dollar_popcorn` holds the two shared
tools that exist today.

| Step | What | Gate | Tool |
| --- | --- | --- | --- |
| 0 | Baseline, once per channel: last 28 days in Studio | Impressions, click-through, average view duration and first-30-second retention are written to `learning.md` | Read-only Studio; to automate |
| 1 | Season plan | 7 briefs, one person and one passage each, none repeating the catalog | agent |
| 2 | Scripture ledger | Every entry matches the local public-domain text exactly | **to build**: checker and text file |
| 3 | Script as `episode.json` | Word and sentence budgets of section 4; hook rules; 18 to 24 prayer lines; every citation in the ledger; nothing from Hard rule 2 | **to build**: validator |
| 4 | Build | `python3 $KIT/build_episode.py $RUN/episode.json` prints the counts | exists |
| 5 | Narration | `PYTHONPATH=. python3 scripts/story_and_prayer/narrate_chatgpt.py $RUN/narration.json`; coverage 100%, no weak sentence; the Gemini script is the alternative | exists |
| 6 | Images | One per scene, no letters in any image, the same person in every scene; look at the contact sheet | Codex image tool, ChatGPT web fallback |
| 7 | Render | No shot over 25 s; duration equals the timeline; -19 to -15 LUFS, peak below -1 dBFS | **to build**: stills renderer |
| 8 | Package | Section 6; the thumbnail reads at 320 pixels | channel prompts; chapters **to build** |
| 9 | Page and Short | `page.md` uses only ledger Scripture; the Short stands alone | agent |
| 10 | Review and stop | Watch once at normal speed; report paths, duration, loudness and doubts to the owner | agent |
| 11 | Upload, after approval | Channel ID verified first; `upload.json` written; [upload recovery](UPLOAD-RECOVERY.md) | existing upload path |
| 12 | Measure | `scorecard.json` at 48 hours, 7 days and 28 days | Read-only Studio |

Narration is the ChatGPT web Read aloud pass of the [episode pipeline](channels/story-and-prayer-pipeline.md),
Step 4. Measured on 2026-12-07 with episode 1: the whole 2,439-word text took 114 seconds (reply 42 s,
Read aloud capture 40 s, word alignment 21 s) and gave 12.6 minutes of audio, so Cove reads about 3.2
words per second including pauses; the Gemini sentence-by-sentence path had recorded 22 of 188
sentences in 90 minutes. For a 14 to 17 minute episode the text needs about 2,700 to 3,300 words:
correct the word budget of future scripts, never the audio. Gemini's two sessions also narrate Nine
Dollar Popcorn and every Gemini Short, so the cadence limit of one Gemini-narrated episode per day
applies only when this channel uses the alternative path.

## 9. Roles

| Role | Does | Never |
| --- | --- | --- |
| Showrunner | Season plan, briefs, final review, the variable under test | Produces without a written brief |
| Writer | `episode.json`, `page.md` | Verifies its own Scripture |
| Verifier | `scripture.json`, the Hard rule 2 read | Edits the script; it reports |
| Producer | Narration, images, render | Changes a sentence, the pace or the voice |
| Packager | Metadata, thumbnail, chapters, pinned comment | Promises what the first 30 seconds do not deliver |
| Analyst | Scorecards, season review, next variable | Changes two things at once |

A cheaper model can take Writer, Producer and Packager from a complete brief. The Showrunner
reviews every episode against the ledger before it is offered to the owner.

## 10. Scorecard

Per episode, from Studio: impressions, click-through rate, views, average view duration,
average percentage viewed, audience retention at 0:30 and at the start of the prayer, likes,
comments, subscribers gained and end-screen clicks. From the site, when it exists: clicks by UTM
and e-mail sign-ups. From production: minutes of narration, image and render time, and failures.

## 11. The improvement loop

1. **Control.** During a season the channel's other daily slot keeps the current format. Compare
   the season's seven episodes with the control videos of the same days.
2. **One variable** from the backlog, chosen by where the funnel leaks:

| Signal | Points to | Variable to test next |
| --- | --- | --- |
| Few impressions on every video | Topic and packaging history | Titles built from the channel's most viewed themes |
| Impressions but low click-through | Thumbnail or title | The thumbnail subject; the title shape |
| Sharp drop before 0:30 | The cold open | A shorter open; the question in the first sentence |
| Steady decline | Pacing | Shot length; sentence length; the re-hook position |
| A cliff at one timestamp | That scene | Its type and length |
| Viewers leave before the prayer | The reflection segment | Its length; moving the prayer earlier |
| Rewatches at the prayer | The prayer works | A prayer-only cut; a bed under the prayer |
| Views but no link clicks | The product line | Its wording; the pinned comment |

3. **Decision rule.** With tens of views, one video proves nothing. Adopt a change only when at
   least 5 of the 7 episodes beat the control median on the target metric and no other metric
   gets worse. Otherwise record "no signal" and keep the cheaper option.
4. **Record.** Append to `.local/ytbot/channels/<slug>/story-prayer/learning.md`: date, season,
   variable, the numbers and the decision. An adopted change updates this document through a PR.
5. **Stop rule.** If three seasons move nothing, stop polishing production and change the
   theme, the packaging or the cadence instead.

## 12. Owner decisions before the pilot

The pilot runs on **Story & Prayer**, the channel the owner converted for this product on
2026-12-07. It has no earlier voice, description or cadence rule, so it starts with the ChatGPT web
Read aloud voice (Cove, owner decision 2026-12-07; Gemini sentence by sentence stays the
alternative), the product line and the description link.

1. **Pilot go-ahead.** The owner asked for the pilot on 2026-12-07 (Hannah, day one of The
   Waiting Season), approved the format and asked for the episode and its Short to be scheduled
   the same day. Further episodes are produced and uploaded only on the owner's request.
2. **Cadence.** One Story and Prayer episode per day in total across all channels.
3. **Music under the prayer** stays off until it is tested as a variable.
4. **The two older channels.** Moving the format to Whispers From Heaven or the word of
   reflection later needs two rule changes: AGENTS.md keeps their long videos on ChatGPT Read
   aloud (Cove), and the Whispers profile forbids a call to action in the description.

## 13. Not built yet

The Scripture checker, the `episode.json` validator, the stills renderer and the packager exist
since 2026-12-07 in `scripts/story_and_prayer/`; see the
[episode pipeline](channels/story-and-prayer-pipeline.md). Still missing:

- The companion page and the Short of an episode (steps 9 and the Short in section 8).
- Adding an episode to its season playlist and posting the pinned comment in Studio.
- Reading the scorecard from Studio.
