"""Turn one episode file into the narration script and the storyboard, already aligned.

    python3 scripts/nine_dollar_popcorn/build_episode.py RUN_DIR/episode.json

An episode lists its scenes in order, and each scene lists the sentences spoken over it. Writing
both in one place makes it impossible for picture and voice to drift apart:

    {"title": "...", "tall_title": "...",
     "music": [{"bed": "counting_house", "from": "hook", "to": "chapter-2"}],
     "scenes": [
       {"id": "hook", "type": "hook_price", "prop": "popcorn_plain", "price": "$9",
        "say": ["A large popcorn costs nine dollars.",
                {"text": "The corn costs pennies.", "say": "The corn... costs pennies.", "pause": 0.6}]}
     ]}

It writes narration.json (sentence ids s001, s002, ...), storyboard.json (each scene tied to
its sentence ids) and article.txt (the clean script, for word counts and the description).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def build(episode: dict) -> tuple[dict, dict, str]:
    sentences, scenes, counter = [], [], 0
    for scene in episode["scenes"]:
        spoken = scene.get("say", [])
        ids = []
        for item in spoken:
            counter += 1
            entry = {"text": item} if isinstance(item, str) else dict(item)
            sentence = {"id": f"s{counter:03d}", "text": entry["text"]}
            if entry.get("say"):
                sentence["say"] = entry["say"]
            if "pause" in entry:
                sentence["pause_after"] = entry["pause"]
            sentences.append(sentence)
            ids.append(sentence["id"])
        # A cue that lands in the last third of the scene's final sentence needs time on screen.
        for cue in scene.get("cue", []):
            if isinstance(cue, list) and ids and cue[0] == len(ids) - 1:
                last = sentences[-1]
                words = last["text"].lower().split()
                late = (isinstance(cue[1], str) and next((i for i, w in enumerate(words) if w.strip(".,!?:;\"'")
                                                         .startswith(cue[1].lower())), 0) >= len(words) * 0.6)
                if late:
                    last["pause_after"] = max(last.get("pause_after", 0.0), 0.9)
        board_scene = {key: value for key, value in scene.items() if key != "say"}
        if ids:
            board_scene["sentences"] = ids
        scenes.append(board_scene)
    narration = {"lead_in": episode.get("lead_in", 0.35), "pause": episode.get("pause", 0.3),
                 "tail": episode.get("tail", 0.6), "sentences": sentences}
    board = {key: episode[key] for key in ("title", "tall_title", "fps", "scene_lead", "scene_tail")
             if key in episode}
    board.update({"narration": "narration.wav", "timeline": "timeline.json",
                  "music": episode.get("music", []), "scenes": scenes})
    article = "\n\n".join(" ".join(s["text"] for s in sentences[start:start + 5])
                          for start in range(0, len(sentences), 5))
    return narration, board, article + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("episode", type=Path)
    options = parser.parse_args()
    episode = json.loads(options.episode.read_text(encoding="utf-8"))
    narration, board, article = build(episode)
    folder = options.episode.parent
    (folder / "narration.json").write_text(json.dumps(narration, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    (folder / "storyboard.json").write_text(json.dumps(board, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
    (folder / "article.txt").write_text(article, encoding="utf-8")
    words = sum(len(s["text"].split()) for s in narration["sentences"])
    print(f"{len(board['scenes'])} scenes, {len(narration['sentences'])} sentences, {words} words -> {folder}")


if __name__ == "__main__":
    main()
