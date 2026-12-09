"""Deterministic baseline director: narration segments -> storyboard dict.

It needs no network and no model, so the whole pipeline is testable offline and the framework always
has a fallback when a language-model director fails. It reads the narration with small English and
Brazilian-Portuguese lexicons, groups segments into scenes, and picks one *beat template* per scene
(walk, burden, slump, rest, think, release, ...). Persistent state (position, posture, carried stones)
flows between scenes through ``from_previous`` entities, and every time comes from real segment
timestamps referenced by id, never invented durations.

An LLM director (see ``llm.py``) emits the same dict shape; both go through the same validator.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

GROUND = 0.78
MAX_LEFT_BEHIND = 3    # released stones and benches kept in the world; older ones are dropped
WORLD = (-0.4, 2.4)   # the hero turns around at these stage x limits so long stories stay inside the world
HERO = "hero"
CHARACTER_ID = "protagonist"

LEXICON = {
    "burden": ("stone", "rock", "weight", "heavy", "burden", "expectation", "pressure", "carry", "carrying",
               "pedra", "peso", "pesad", "expectativa", "fardo", "pressão", "carreg"),
    "receive": ("handed", "gave", "given", "arrived", "another", "added", "placed", "piled", "entregou", "deu",
                "recebeu", "outra", "mais uma", "colocou"),
    "tired": ("tired", "exhausted", "weary", "bend", "bent", "slower", "shorter", "cansad", "exaust", "curv", "lent"),
    "sit": ("sat ", "sit ", "sat down", "rest", "stopped", "sentou", "sentar", "descans", "parou"),
    "release": ("set it down", "put it down", "took one", "off his back", "off her back", "let go", "left behind",
                "released", "soltou", "deixou", "largou", "tirou", "pôs no chão"),
    "walk": ("walk", "road", "journey", "path", "steps", "caminh", "estrada", "jornada", "passo", "andou"),
    "run": ("ran ", "run ", "rush", "hurr", "correu", "corr", "pressa"),
    "look_down": ("eyes fell", "ground", "looked down", "head down", "olhos", "chão", "cabeça baixa", "olhou para baixo"),
    "think": ("question", "wonder", "asked", "whose", "why", "pergunt", "quem", "por que", "pensou"),
    "point": ("pointed", "showed", "over there", "apontou", "mostrou", "ali"),
    "wave": ("hello", "greeted", "welcome", "goodbye", "waved", "oi,", "olá", "acenou", "tchau", "bem-vind"),
    "happy": ("happy", "joy", "smile", "laugh", "feliz", "alegr", "sorri"),
    "sad": ("sad", "lonely", "grief", "cry", "alone", "triste", "sozinh", "chorou", "dor "),
    "worried": ("worr", "afraid", "fear", "anxious", "preocup", "medo", "ansios", "heavy enough"),
    "surprise": ("suddenly", "surpris", "shock", "unexpected", "de repente", "surpresa", "inesperad"),
    "relief": ("relief", "lighter", "peace", "calm", "free", "alívio", "paz", "calma", "livre", "leve"),
}
ENVIRONMENT_CUES = {
    "forest": ("forest", "woods", "floresta", "mata"),
    "road": ("highway", "road", "estrada"),
    "mountains": ("mountain", "peak", "montanha", "serra"),
    "city": ("city", "street", "crowd", "cidade", "rua", "multidão"),
    "room": ("bedroom", "living room", "quarto", "sala de casa"),
    "office": ("office", "career", "desk", "escritório", "carreira"),
}
METAPHOR_CUES = {
    "clock": ("time", "clock", "deadline", "tempo", "relógio", "prazo"),
    "door": ("door", "opportunity", "chance", "porta", "oportunidade"),
    "heart": ("heart", "love", "coração", "amor"),
    "lamp": ("idea", "insight", "light", "ideia", "luz"),
    "book": ("book", "read", "page", "livro", "ler", "página"),
}
STONE_LABELS = {"en": ("success", "duty", "image", "approval", "status"),
                "pt": ("sucesso", "dever", "imagem", "aprovação", "status")}
LABEL_PATTERN = {"en": re.compile(r"\bbe ([\w-]+)", re.I), "pt": re.compile(r"\b(?:seja|ser) ([\w-]+)", re.I)}


@dataclass
class _State:
    x: float = 0.18
    posture: str = "stand"
    emotion: str = "neutral"
    env: str = "empty_landscape"
    stones: list = field(default_factory=list)       # carried stone entity ids, oldest first
    declared: dict = field(default_factory=dict)      # persistent object entities: id -> spec
    bench: tuple[str, float] | None = None
    scene_no: int = 0
    stones_made: int = 0
    heading: float = 1.0                              # +1 walks right, -1 walks left
    seat: str | None = None                           # bench the hero is sitting on
    ground: dict = field(default_factory=dict)        # released objects left behind: id -> stage x


def _has(text: str, key: str, table=LEXICON) -> bool:
    return any(word in text for word in table[key])


class DeterministicPlanner:
    def __init__(self, style: str = "minimalist_ink", seed: int = 1, language: str = "en", portrait: bool = True,
                 min_scene: float | None = None, max_scene: float | None = None):
        self.style, self.seed, self.language, self.portrait = style, seed, language, portrait
        self.min_scene = min_scene if min_scene is not None else (2.5 if portrait else 3.5)
        self.max_scene = max_scene if max_scene is not None else (12.0 if portrait else 16.0)
        self.body_per_stage = 1.5 if portrait else 4.0   # rough walking-distance conversion for pacing

    # ------------------------------------------------------------------ public
    def plan(self, title: str, segments: list[dict]) -> dict:
        segs = [dict(s) for s in segments]
        for i, s in enumerate(segs):
            s.setdefault("id", f"seg_{i + 1:03d}")
        groups = self.group(segs)
        state = _State()
        scenes = []
        for i, group in enumerate(groups):
            nxt = groups[i + 1][0]["start"] if i + 1 < len(groups) else group[-1]["end"]
            scenes.append(self._scene(group, max(1.0, nxt - group[0]["start"]), state, first=i == 0))
        return {
            "schema_version": "1.0", "title": title, "seed": self.seed, "style": self.style,
            "characters": {CHARACTER_ID: {"type": "stickman", "appearance": {"body_scale": 1.0}}},
            "narration": {"segments": [{"id": s["id"], "start": s["start"], "end": s["end"], "text": s["text"]} for s in segs]},
            "scenes": scenes,
            "meta": {"director": "deterministic", "language": self.language},
        }

    def group(self, segs: list[dict]) -> list[list[dict]]:
        """Group consecutive segments into scenes at sentence ends, bounded by min/max duration."""
        groups, current = [], []
        for seg in segs:
            current.append(seg)
            elapsed = seg["end"] - current[0]["start"]
            ends_sentence = seg["text"].rstrip().endswith((".", "!", "?", "…"))
            if elapsed >= self.max_scene or (elapsed >= self.min_scene and ends_sentence):
                groups.append(current)
                current = []
        if current:
            if groups and current[-1]["end"] - current[0]["start"] < self.min_scene * 0.6:
                groups[-1].extend(current)
            else:
                groups.append(current)
        return groups

    # ------------------------------------------------------------------ one scene
    def _scene(self, group: list[dict], length: float, st: _State, first: bool) -> dict:
        text = " ".join(s["text"] for s in group).lower() + " "
        st.scene_no += 1
        sid = f"scene_{st.scene_no:03d}"
        for left_behind, x in list(st.ground.items()):   # objects left far behind (or too many of them) leave the frame
            if left_behind == st.seat:
                continue
            if abs(x - st.x) > 1.6 or len(st.ground) > MAX_LEFT_BEHIND:
                st.ground.pop(left_behind)
                st.declared.pop(left_behind, None)
        template = self._template(text, st)
        env = next((e for e, words in ENVIRONMENT_CUES.items() if any(w in text for w in words)), st.env)
        if env != st.env:
            st.env, st.bench = env, None
            st.declared = {k: v for k, v in st.declared.items() if v.get("asset") == "stone"}
        emotion = self._emotion(text, template, st)
        entities: list[dict] = []
        actions: list[dict] = []
        hero = {"id": HERO, "character": CHARACTER_ID}
        if first:
            hero.update(position=[st.x, GROUND], emotion=emotion, facing="right")
        else:
            hero["from_previous"] = True
        entities.append(hero)
        for sid_, spec in st.declared.items():
            entities.append({"id": sid_, **spec, "from_previous": True})

        getattr(self, f"_t_{template}")(text, length, st, entities, actions)
        if emotion != st.emotion and (first is False or emotion != "neutral"):
            actions.append({"target": HERO, "type": "emotion", "value": emotion, "start": 0.2, "duration": 0.8})
        st.emotion = emotion

        scene = {"id": sid, "narration": {"segments": [s["id"] for s in group]}, "environment": st.env,
                 "entities": entities, "actions": sorted(actions, key=lambda a: a["start"]),
                 "camera": self._camera(template, length), "camera_start": "reset" if first else "continue"}
        scene["transition"] = ({"type": "cut", "duration": 0.0} if first else
                               {"type": "dip" if template == "release" else "fade", "duration": 0.5})
        return scene

    def _template(self, text: str, st: _State) -> str:
        if _has(text, "release") and st.stones:
            return "release"
        if _has(text, "burden") and _has(text, "receive"):
            return "burden"
        if _has(text, "sit") and not _has(text, "release"):
            return "rest"
        if _has(text, "look_down") or _has(text, "tired") or (_has(text, "burden") and st.stones):
            return "slump"
        if _has(text, "think"):
            return "think"
        if _has(text, "wave"):
            return "wave"
        if _has(text, "point"):
            return "point"
        if _has(text, "run"):
            return "run"
        return "walk"

    def _emotion(self, text: str, template: str, st: _State) -> str:
        if template == "release" or _has(text, "relief"):
            return "relieved"
        if template == "rest":
            return "tired"
        for key in ("tired", "sad", "worried", "surprise", "happy"):
            if _has(text, key):
                return {"surprise": "surprised"}.get(key, key)
        if template == "burden":
            return "worried"
        if template == "slump":
            return "tired"
        return st.emotion if st.stones else "neutral"

    def _camera(self, template: str, length: float):
        follow = {"type": "follow", "target": HERO, "strength": 0.9}
        zoom = {"burden": "zoom_in", "slump": "slow_zoom_in", "rest": "slow_zoom_in", "think": "slow_zoom_in",
                "release": "zoom_out", "point": "zoom_in", "wave": "slow_zoom_in"}.get(template)
        return [follow] + ([{"type": zoom}] if zoom else [])

    # ------------------------------------------------------------------ templates
    def _stand_first(self, st: _State, actions: list, at: float = 0.0) -> float:
        if st.posture == "sit":
            actions.append({"target": HERO, "type": "stand", "start": at, "duration": 1.2})
            st.posture, st.seat = "stand", None
            return at + 1.3
        return at

    def _walk(self, st: _State, actions: list, start: float, duration: float, kind: str = "walk",
              pace: float = 0.5) -> None:
        distance = max(0.12, min(1.4, pace * duration / self.body_per_stage))
        if not WORLD[0] <= st.x + st.heading * distance <= WORLD[1]:
            st.heading = -st.heading
        st.x = round(min(max(st.x + st.heading * distance, WORLD[0]), WORLD[1]), 3)
        actions.append({"target": HERO, "type": kind, "to": [st.x, GROUND], "start": round(start, 2),
                        "duration": round(duration, 2)})

    def _t_walk(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        self._walk(st, actions, t + 0.1, max(1.0, length - t - 0.4), pace=0.5 if st.stones else 0.65)

    def _t_run(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        self._walk(st, actions, t + 0.1, max(1.0, length - t - 0.4), "run", pace=1.5)

    def _label(self, text: str, st: _State) -> str:
        found = LABEL_PATTERN[self.language].search(text)
        if found and found.group(1).lower() not in ("a", "the", "um", "uma", "o", "a"):
            return found.group(1)[:20].lower()
        labels = STONE_LABELS[self.language]
        return labels[st.stones_made % len(labels)]

    def _t_burden(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        st.stones_made += 1
        stone_id = f"stone_{st.stones_made}"
        spec = {"asset": "stone", "label": self._label(text, st)}
        st.declared[stone_id] = spec
        land = max(t + 0.5, min(length * 0.35, 2.0))
        entities.append({"id": stone_id, **spec, "position": [round(st.x + 0.25 * st.heading, 3), -0.25]})
        actions.append({"target": HERO, "type": "receive", "object": stone_id, "point": "back",
                        "start": round(land, 2), "duration": 0.9})
        st.stones.append(stone_id)
        self._walk(st, actions, t + 0.2, max(1.0, length - t - 0.7), pace=0.4)

    def _t_slump(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        actions.append({"target": HERO, "type": "look_down", "start": round(t + 0.2, 2),
                        "duration": round(min(1.2, length / 2), 2), "hold": True})
        self._walk(st, actions, t + 0.2, max(1.0, length - t - 0.5), pace=0.28)

    def _t_rest(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        bench_x = round(st.x + 0.32 * st.heading, 3)
        bench_id = f"bench_{st.scene_no}"
        st.bench = (bench_id, bench_x)
        entities.append({"id": bench_id, "asset": "bench", "position": [bench_x, GROUND], "layer": -1})
        st.declared[bench_id] = {"asset": "bench", "position": [bench_x, GROUND]}
        st.ground[bench_id] = bench_x
        walk_len = max(0.8, min(2.5, length * 0.4))
        st.x = round(bench_x - 0.02 * st.heading, 3)
        actions.append({"target": HERO, "type": "walk", "to": [st.x, GROUND], "start": round(t + 0.1, 2),
                        "duration": round(walk_len, 2)})
        sit_at = t + 0.1 + walk_len + 0.1
        actions.append({"target": HERO, "type": "sit", "on": bench_id, "start": round(sit_at, 2),
                        "duration": round(min(1.6, max(0.8, length - sit_at - 0.2)), 2)})
        actions.append({"target": HERO, "type": "look_down", "start": round(sit_at, 2), "hold": True,
                        "duration": round(min(1.4, max(0.6, length - sit_at - 0.2)), 2)})
        st.posture, st.seat = "sit", bench_id

    def _object_for(self, text: str) -> str:
        return next((a for a, words in METAPHOR_CUES.items() if any(w in text for w in words)), "lamp")

    def _t_think(self, text, length, st, entities, actions):
        asset = self._object_for(text)
        oid = f"symbol_{st.scene_no}"
        side = (0.22 if st.posture == "stand" else 0.3) * st.heading
        entities.append({"id": oid, "asset": asset, "position": [round(st.x + side, 3), GROUND], "opacity": 0.0,
                         **({"params": {"elevation": 1.0}} if asset == "clock" else {})})
        actions.append({"target": oid, "type": "fade", "value": 1.0, "start": 0.6, "duration": 0.8})
        actions.append({"target": HERO, "type": "look_up", "start": 0.4, "duration": round(min(1.6, length - 0.8), 2)})
        if st.posture == "stand":
            actions.append({"target": HERO, "type": "idle", "start": 0.0, "duration": 0.5})

    def _t_wave(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        actions.append({"target": HERO, "type": "wave", "start": round(t + 0.2, 2), "duration": round(min(2.2, length - t - 0.4), 2)})

    def _t_point(self, text, length, st, entities, actions):
        t = self._stand_first(st, actions)
        actions.append({"target": HERO, "type": "point", "at": [round(st.x + 0.6 * st.heading, 3), GROUND - 0.1],
                        "start": round(t + 0.3, 2), "duration": round(min(2.0, length - t - 0.5), 2)})

    def _t_release(self, text, length, st, entities, actions):
        stone_id = st.stones.pop()
        label = st.declared.pop(stone_id, {}).get("label") or "stone"
        facing_x = round(st.x + 0.07 * st.heading, 3)
        t = 0.3
        actions.append({"target": HERO, "type": "put_down", "object": stone_id, "start": t, "duration": 1.0,
                        "to": [facing_x, GROUND + 0.02]})
        # the stone stays in the world on the ground: keep declaring it while it is still near the hero
        st.declared[stone_id] = {"asset": "stone", "label": label}
        st.ground[stone_id] = facing_x
        if st.posture == "sit":
            actions.append({"target": HERO, "type": "stand", "start": round(t + 1.2, 2), "duration": 1.3})
            st.posture, st.seat = "stand", None
        actions.append({"target": HERO, "type": "look_up", "start": 0.3, "duration": 1.6})
