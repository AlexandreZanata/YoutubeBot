"""The film's soundtrack: the untouched voice on its timeline, original music, ambience and effects.

    FILM = {...,
        "score": [{"mood": "wonder", "at": P(0), "until": E(2), "gain": 1.0}],     # optional: music by hand
        "sfx": [{"name": "bell", "at": A(3, "morning"), "gain": 1.0}],             # optional: extra effects
        "music_gain": 0.2, "voice_gain_db": 0.0,
    }

Without ``score`` the music follows the shots: consecutive shots that ask for the same mood share one cue.
Every shot may carry ``"sound": {"bed": "night", "mood": "peace", "sfx": [["shimmer", 1.2]]}`` (effect times
are seconds inside the shot); shots made with ``moment()`` already do.
"""

import subprocess

import numpy as np

from . import sound
from .sound import RATE

VOICE_CHAIN = ("highpass=f=62,equalizer=f=220:t=q:w=1.0:g=-1.2,equalizer=f=3300:t=q:w=1.1:g=1.6,"
               "volume={gain}dB,acompressor=threshold=0.28:ratio=2.2:attack=8:release=140:makeup=1,"
               "alimiter=limit=0.84:level=false:attack=4:release=60")


def voice_track(project, total):
    """The captured voice laid on the film timeline; cuts fall inside the narrator's own pauses."""
    source = project.work / "audio" / "narration_48k.wav"
    out = np.zeros(total, dtype=np.float32)
    if not source.is_file() or not project.timing:
        return out, False
    voice = sound.read_wav(source)[:, 0]
    fade = int(0.012 * RATE)
    for start, end, film_start in project.line.segments:
        a, b = int(round(start * RATE)), min(len(voice), int(round(end * RATE)))
        piece = voice[a:b].copy()
        if len(piece) > 2 * fade:
            piece[:fade] *= np.linspace(0, 1, fade)
            piece[-fade:] *= np.linspace(1, 0, fade)
        at = int(round(film_start * RATE))
        piece = piece[: max(0, total - at)]
        out[at:at + len(piece)] += piece
    return out, True


def plan(project):
    """What will be heard, as plain lists: music cues, ambience spans and effects, all in film seconds."""
    line, film = project.line, project.film
    shots = project.shots()
    cues = []
    if film.get("score"):
        for entry in film["score"]:
            start = line.resolve(entry["at"])
            end = line.resolve(entry["until"]) if "until" in entry else start + float(entry.get("length", 12.0))
            cues.append({"mood": entry["mood"], "start": start, "end": end, "gain": float(entry.get("gain", 1.0)), "seed": int(entry.get("seed", 1))})
    else:
        for spec in shots:
            wanted = (spec.get("sound") or {}).get("mood")
            if not wanted:
                continue
            end = spec["start"] + spec["length"]
            if cues and cues[-1]["mood"] == wanted and abs(cues[-1]["end"] - spec["start"]) < 0.05:
                cues[-1]["end"] = end
            else:
                cues.append({"mood": wanted, "start": spec["start"], "end": end, "gain": 1.0, "seed": len(cues) + 1})
    beds, effects = [], []
    for spec in shots:
        heard = spec.get("sound") or {}
        if heard.get("bed"):
            end = spec["start"] + spec["length"]
            if beds and beds[-1]["bed"] == heard["bed"] and abs(beds[-1]["end"] - spec["start"]) < 0.05:
                beds[-1]["end"] = end
            else:
                beds.append({"bed": heard["bed"], "start": spec["start"], "end": end})
        for name, second in heard.get("sfx") or []:
            if second < spec["length"]:
                effects.append({"name": name, "at": spec["start"] + second, "gain": 1.0})
    for entry in film.get("sfx") or []:
        effects.append({"name": entry["name"], "at": line.resolve(entry["at"]), "gain": float(entry.get("gain", 1.0))})
    return {"cues": cues, "beds": beds, "effects": sorted(effects, key=lambda item: item["at"])}


def problems(project):
    """Sound requests that cannot be met, as sentences."""
    found = []
    for spec in project.film.get("shots", []):
        heard = spec.get("sound") or {}
        where = f"shot {spec.get('id', '?')}: "
        if heard.get("bed") and heard["bed"] not in sound.BEDS:
            found.append(where + f"unknown ambience bed {heard['bed']!r}; choose one of {', '.join(sorted(sound.BEDS))}.")
        if heard.get("mood") and heard["mood"] not in sound.MOODS:
            found.append(where + f"unknown music mood {heard['mood']!r}; choose one of {', '.join(sorted(sound.MOODS))}.")
        for name, _second in heard.get("sfx") or []:
            if name not in sound.EFFECTS:
                found.append(where + f"unknown sound effect {name!r}; choose one of {', '.join(sorted(sound.EFFECTS))}.")
    for entry in project.film.get("score") or []:
        if entry.get("mood") not in sound.MOODS:
            found.append(f"score: unknown music mood {entry.get('mood')!r}; choose one of {', '.join(sorted(sound.MOODS))}.")
    for entry in project.film.get("sfx") or []:
        if entry.get("name") not in sound.EFFECTS:
            found.append(f"sfx: unknown sound effect {entry.get('name')!r}; choose one of {', '.join(sorted(sound.EFFECTS))}.")
    return found


def build(project, log=print):
    """Write audio/mix.wav (the film's sound) and audio/score.wav (music, ambience and effects without the voice)."""
    folder = project.work / "audio"
    folder.mkdir(parents=True, exist_ok=True)
    line = project.line
    total = int(round(line.duration * RATE))
    raw, spoken = voice_track(project, total)
    voice = raw
    if spoken:
        sound.write_wav(folder / "voice_timeline_raw.wav", raw)
        chain = VOICE_CHAIN.format(gain=round(12.4 + float(project.film.get("voice_gain_db", 0.0)), 2))
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(folder / "voice_timeline_raw.wav"), "-af", chain,
                        "-ar", str(RATE), "-c:a", "pcm_s16le", str(folder / "voice_timeline.wav")], check=True)
        voice = sound.read_wav(folder / "voice_timeline.wav")[:total, 0]
        voice = np.pad(voice, (0, max(0, total - len(voice))))
    heard = plan(project)
    music = np.zeros((total, 2), dtype=np.float32)
    for cue in heard["cues"]:
        length = max(3.0, cue["end"] - cue["start"] + 1.5)
        piece = sound.mood(cue["mood"], length, cue["seed"], cue["gain"])
        at = max(0, int(round(cue["start"] * RATE)))
        piece = piece[: max(0, total - at)]
        music[at:at + len(piece)] += piece
    if heard["cues"]:
        music = sound.reverb(music)
    ambience = np.zeros((total, 2), dtype=np.float32)
    edge = int(0.6 * RATE)
    for entry in heard["beds"]:
        a, b = max(0, int(round(entry["start"] * RATE)) - edge // 2), min(total, int(round(entry["end"] * RATE)) + edge // 2)
        if b - a < 2 * edge:
            continue
        piece = sound.bed(entry["bed"], (b - a) / RATE)[: b - a].copy()
        piece[:edge] *= np.linspace(0, 1, edge)[:, None]
        piece[-edge:] *= np.linspace(1, 0, edge)[:, None]
        ambience[a:b] += piece
    effects = np.zeros((total, 2), dtype=np.float32)
    for index, entry in enumerate(heard["effects"]):
        sound.place(effects, entry["at"], sound.effect(entry["name"], seed=1 + index % 5), 0.4 + 0.2 * (index % 2), entry["gain"])
    if heard["effects"]:
        effects = sound.reverb(effects, wet=0.18, dry=0.9)
    duck = sound.duck(voice)[:, None] if spoken else np.ones((total, 1), dtype=np.float32)
    music_gain = float(project.film.get("music_gain", 0.2 if spoken else 0.5))
    fade = np.ones(total, dtype=np.float32)
    head = int(min(1.5, line.duration * 0.1) * RATE)
    tail = int(min(5.0, line.duration * 0.12) * RATE)
    fade[:head] = np.linspace(0, 1, head) ** 2
    fade[-tail:] = np.linspace(1, 0, tail) ** 2
    backing = (music * music_gain * duck + ambience * float(project.film.get("ambience_gain", 0.8))
               + effects * float(project.film.get("effects_gain", 0.6)) * (0.55 + 0.45 * duck)) * fade[:, None]
    sound.write_wav(folder / "score.wav", backing)
    mix = backing + voice[:, None]
    peak = float(np.abs(mix).max())
    if peak > 0.94:
        mix *= 0.94 / peak
    sound.write_wav(folder / "mix.wav", mix)
    log(f"mix {line.duration:.2f}s: {len(heard['cues'])} music cues, {len(heard['beds'])} ambience spans, {len(heard['effects'])} effects; "
        f"peak {peak:.3f}; voice {'on its timeline' if spoken else 'absent (silent film)'}")
    return folder / "mix.wav"
