# AI cinematic director

The director turns a story into a storyboard. It never produces code and never decides real time: it
references narration segments by id and the compiler resolves them.

## Steps

1. Global analysis, 2. persistent characters, 3. visual identity (**visual bible**), 4. semantic scenes,
5. scenes tied to narration segments, 6. movements and interactions, 7. camera, 8. storyboard JSON,
9. validation (with repair), 10. compilation to the executable timeline.

Implementation: `director/planner.py` (offline baseline), `director/llm.py` (model director),
`director/prompts.py`, `director/validator.py`, `director/compiler.py`.

## Deterministic planner (always available)

`DeterministicPlanner(style, seed, language, portrait).plan(title, segments)`:

- groups segments into scenes at sentence ends (portrait 2.5-12 s, landscape 3.5-16 s);
- reads English and Brazilian-Portuguese lexicons to pick a *beat template* per scene:
  `walk run burden slump rest think wave point release`;
- keeps state between scenes (heading, position, posture, carried stones) and emits `from_previous` entities;
- turns "Be successful, they said" into a stone labelled *successful*; lamp/clock/door/heart/book appear as
  metaphors on `think` scenes; environments follow cues (forest, road, mountains, city, room, office);
- turns the hero around at the world limits and forgets objects left far behind, so a 30-minute story stays
  small (<= 12 entities per scene) and valid;
- adds a `follow` camera plus a zoom that matches the beat (slow push-in for tiredness, zoom out for relief).

It is intentionally simple. It proves the pipeline offline and is the fallback for every failure below.

## Language-model director

```python
from procedural_animation.director.llm import LLMDirector
director = LLMDirector(complete=my_callable, style="minimalist_ink", language="en", portrait=True)
storyboard = director.plan(title, segments, audio_duration=duration)       # dict, validated
long = director.plan_chapters(title, segments, chapter_seconds=150)        # long videos
```

`complete(system, user) -> str` is any callable: a local model, a browser chat, a test double. The framework
imposes no provider, key or cost, and none is configured by default.

- The system prompt is generated from the live catalogs (actions, assets, camera, easings, styles) plus a
  valid example, so it cannot drift from the engine. It forbids inventing timestamps.
- The reply goes through `check_director_output`: JSON extraction (plain, fenced or surrounded by prose), the
  full validator, and a language check (Portuguese channels reject English labels).
- Invalid replies are returned to the model with the **exact error list** (`repair_prompt`), up to
  `max_repairs` (default 2). A failing call or exhausted repairs falls back to the deterministic planner
  (`meta.director = "deterministic-fallback"`), so a bad response never stops a video.
- **Chapters**: `split_chapters` cuts long narrations (~150 s); each chapter prompt carries the same
  visual bible and the previous chapter's end state; scene ids are prefixed per chapter and merged.

## Visual bible

`build_visual_bible(title, style, language, seed)` -> characters, motifs, rules. YoutubeBot stores it as
`visual_bible.json` per run and passes it to every chapter, so identity and metaphors stay consistent.

## Policies

- Zaflas is Brazilian Portuguese: lexicons, stone labels and the language check use `pt`; the integration also
  rejects an English transcript before rendering.
- Documentary/scientific channels are refused by the integration unless explicitly allowed (then labelled).
- The director never receives accounts, cookies or credentials, and its output is data: nothing it returns is
  executed.
