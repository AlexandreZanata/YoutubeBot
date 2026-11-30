"""Synthesize the Nine Dollar Popcorn sound library: effects, stingers and music beds.

    python3 scripts/nine_dollar_popcorn/build_audio.py

Every sound is generated here from oscillators and noise, so the channel owns it outright:
no samples, no downloads, no licence to track and nothing Content ID can match. Output is
48 kHz stereo WAV under .local/ytbot/library/nine-dollar-popcorn/audio/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import LIBRARY  # noqa: E402

SR = 48000
AUDIO = LIBRARY / "audio"
A4 = 440.0


def seconds(duration: float) -> np.ndarray:
    return np.arange(int(duration * SR)) / SR


def note(name: str) -> float:
    """'A4' -> 440.0. Sharps as 'C#5', flats as 'Bb3'."""
    table = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    step = table[name[0]] + name.count("#") - name.count("b")
    return A4 * 2 ** ((step + (int(name[-1]) - 4) * 12) / 12)


def noise(duration: float, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1, 1, int(duration * SR))


def band(data: np.ndarray, low: float | None, high: float | None) -> np.ndarray:
    if low and high:
        sos = signal.butter(4, [low, high], "bandpass", fs=SR, output="sos")
    elif low:
        sos = signal.butter(4, low, "highpass", fs=SR, output="sos")
    else:
        sos = signal.butter(4, high, "lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, data)


def sweep(start: float, end: float, duration: float, curve: float = 1.0) -> np.ndarray:
    t = seconds(duration)
    frequency = start + (end - start) * (t / duration) ** curve
    return np.sin(2 * np.pi * np.cumsum(frequency) / SR)


def decay(duration: float, rate: float) -> np.ndarray:
    return np.exp(-seconds(duration) * rate)


def bell_curve(duration: float, centre: float, width: float) -> np.ndarray:
    t = seconds(duration)
    return np.exp(-((t - centre) / width) ** 2)


def place(target: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0) -> None:
    start = int(at * SR)
    end = min(len(target), start + len(sound))
    if end > start:
        target[start:end] += sound[:end - start] * gain


def reverb(data: np.ndarray, length: float = 1.1, wet: float = 0.2, seed: int = 7) -> np.ndarray:
    tail = band(noise(length, seed), 300, 6000) * decay(length, 5.5 / length)
    echo = signal.fftconvolve(data, tail)[:len(data) + len(tail)]
    echo /= max(1e-9, np.abs(echo).max())
    dry = np.concatenate([data, np.zeros(len(tail))])[:len(echo)]
    return dry + echo * wet * np.abs(data).max()


def finish(mono_or_stereo: np.ndarray, peak_db: float = -3.0, fade: float = 0.004) -> np.ndarray:
    data = np.atleast_2d(mono_or_stereo)
    data = np.vstack([data, data]) if data.shape[0] == 1 else data
    data = data / max(1e-9, np.abs(data).max()) * 10 ** (peak_db / 20)
    ramp = int(fade * SR)
    data[:, :ramp] *= np.linspace(0, 1, ramp)
    data[:, -ramp:] *= np.linspace(1, 0, ramp)
    return data.T


def widen(mono: np.ndarray, amount: float = 0.0006) -> np.ndarray:
    """Tiny Haas offset for a stereo image that still sums cleanly to mono."""
    shift = int(amount * SR)
    return np.vstack([mono, np.concatenate([np.zeros(shift), mono])[:len(mono)] * 0.92])


# --- Effects --------------------------------------------------------------------------

def pop(seed: int, pitch: float) -> np.ndarray:
    body = sweep(pitch, 110, 0.09, 0.5) * decay(0.09, 60)
    snap = band(noise(0.09, seed), 1500, 7000) * decay(0.09, 150)
    return body * 0.9 + snap * 0.55


def whoosh(duration: float, seed: int) -> np.ndarray:
    layers = ((250, 900, 0.35), (900, 2800, 0.5), (2800, 9000, 0.62))
    out = np.zeros(int(duration * SR))
    for index, (low, high, centre) in enumerate(layers):
        out += band(noise(duration, seed + index), low, high) * bell_curve(
            duration, duration * centre, duration * 0.2) * (1.0 - index * 0.15)
    return out


def tick() -> np.ndarray:
    return sweep(2100, 1700, 0.03) * decay(0.03, 170) + band(noise(0.03, 3), 3000, 9000) * decay(0.03, 500) * 0.4


def count_up(duration: float) -> np.ndarray:
    out = np.zeros(int((duration + 0.5) * SR))
    count = int(duration * 22)
    for index in range(count):
        at = duration * (index / count) ** 0.82
        place(out, tick() * (0.55 + 0.45 * index / count), at)
    place(out, chime(("E6",), 0.5), duration, 0.9)
    return out


def chime(names: tuple[str, ...], length: float, gap: float = 0.11) -> np.ndarray:
    out = np.zeros(int((length + gap * len(names)) * SR))
    for index, name in enumerate(names):
        frequency = note(name)
        t = seconds(length)
        tone = (np.sin(2 * np.pi * frequency * t) + 0.35 * np.sin(2 * np.pi * frequency * 2.76 * t)
                * np.exp(-t * 9) + 0.2 * np.sin(2 * np.pi * frequency * 5.4 * t) * np.exp(-t * 16))
        place(out, tone * decay(length, 6.5), index * gap)
    return out


def register_bell() -> np.ndarray:
    partials = ((2093, 1.0, 4.2), (2663, 0.6, 5.0), (3148, 0.5, 6.0), (4186, 0.3, 8.0), (5274, 0.2, 10.0))
    t = seconds(1.2)
    return sum(gain * np.sin(2 * np.pi * frequency * t) * np.exp(-t * rate)
               for frequency, gain, rate in partials)


def cash_register() -> np.ndarray:
    out = np.zeros(int(1.6 * SR))
    place(out, band(noise(0.05, 11), None, 2200) * decay(0.05, 80) + sweep(190, 120, 0.05) * decay(0.05, 60), 0.0, 0.8)
    place(out, register_bell(), 0.08, 0.9)
    slide = band(noise(0.2, 12), 300, 1600) * np.linspace(0.2, 1, int(0.2 * SR)) ** 2
    place(out, slide, 0.22, 0.35)
    place(out, sweep(140, 80, 0.09) * decay(0.09, 40), 0.41, 0.8)
    return out


def coin_clink(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = seconds(0.32)
    partials = (3100, 4530, 6210, 8120, 9900)
    return sum(np.sin(2 * np.pi * f * rng.uniform(0.97, 1.03) * t) * np.exp(-t * (14 + i * 5)) / (i + 1)
               for i, f in enumerate(partials)) + band(noise(0.32, seed), 5000, 12000) * decay(0.32, 220) * 0.3


def coin_drop() -> np.ndarray:
    out = np.zeros(int(0.95 * SR))
    for index, at in enumerate((0.0, 0.17, 0.29, 0.37, 0.42, 0.45)):
        place(out, coin_clink(20 + index), at, 0.9 ** (index * 2.2))
    return out


def receipt_print() -> np.ndarray:
    duration = 0.95
    t = seconds(duration)
    gate = (signal.square(2 * np.pi * 52 * t, duty=0.42) + 1) / 2
    printing = band(noise(duration, 31), 900, 4200) * gate * 0.7 + np.sin(2 * np.pi * 104 * t) * 0.12
    out = np.zeros(int(1.3 * SR))
    place(out, printing * np.minimum(1, t * 40), 0.0)
    place(out, band(noise(0.16, 32), 2200, None) * decay(0.16, 26), 1.0, 0.9)
    return out


def stamp() -> np.ndarray:
    return sweep(115, 52, 0.3) * decay(0.3, 15) + band(noise(0.3, 41), None, 1300) * decay(0.3, 90) * 0.7


def boom() -> np.ndarray:
    body = sweep(96, 31, 1.5, 0.35) * decay(1.5, 3.2)
    air = band(noise(1.5, 42), None, 420) * decay(1.5, 5) * 0.5
    return reverb(body + air, 1.4, 0.25, 9)


def riser(duration: float = 2.0) -> np.ndarray:
    t = seconds(duration)
    gain = (t / duration) ** 2.6
    tone = sweep(220, 1760, duration, 2.2) * 0.35
    out = np.zeros(len(t))
    for index, (low, high) in enumerate(((400, 1500), (1500, 5000), (5000, 12000))):
        out += band(noise(duration, 50 + index), low, high) * (t / duration) ** (1.5 + index * 1.5)
    return (out * 0.6 + tone) * gain


def buzz() -> np.ndarray:
    t = seconds(0.34)
    wave = signal.sawtooth(2 * np.pi * 110 * t) + signal.sawtooth(2 * np.pi * 116.5 * t)
    return band(wave, None, 1300) * np.minimum(1, t * 200) * np.minimum(1, (0.34 - t) * 60)


def paper_swish(seed: int) -> np.ndarray:
    duration = 0.24
    return band(noise(duration, seed), 1500, 7500) * bell_curve(duration, 0.09, 0.06)


def type_key(seed: int) -> np.ndarray:
    return (band(noise(0.05, seed), 3000, 9000) * decay(0.05, 300)
            + sweep(260 + seed * 7 % 60, 170, 0.05) * decay(0.05, 90) * 0.7)


def chirp(up: bool) -> np.ndarray:
    tone = sweep(420, 1150, 0.1, 0.7) if up else sweep(1150, 420, 0.1, 0.7)
    return tone * bell_curve(0.1, 0.04, 0.035)


def marimba(name: str, length: float = 0.55) -> np.ndarray:
    frequency, t = note(name), seconds(length)
    return (np.sin(2 * np.pi * frequency * t) * np.exp(-t * 9)
            + 0.45 * np.sin(2 * np.pi * frequency * 4 * t) * np.exp(-t * 34)
            + 0.12 * np.sin(2 * np.pi * frequency * 10 * t) * np.exp(-t * 80))


def heartbeat() -> np.ndarray:
    out = np.zeros(int(1.3 * SR))
    for at, gain in ((0.0, 1.0), (0.26, 0.7)):
        place(out, sweep(74, 44, 0.24) * decay(0.24, 16), at, gain)
    return out


def logo_sting() -> np.ndarray:
    out = np.zeros(int(2.8 * SR))
    for index, (at, pitch) in enumerate(((0.0, 520), (0.13, 640), (0.23, 760))):
        place(out, pop(60 + index, pitch), at, 0.8)
    place(out, register_bell(), 0.36, 0.55)
    for name, gain in (("A2", 0.5), ("E4", 0.32), ("A4", 0.3), ("C#5", 0.26), ("B5", 0.2)):
        place(out, pluck(note(name), 2.2), 0.36, gain)
    ring = reverb(out, 1.3, 0.22, 13)[:int(3.4 * SR)]
    ring[-int(0.6 * SR):] *= np.linspace(1, 0, int(0.6 * SR))
    return ring


# --- Instruments for the beds ---------------------------------------------------------

def pluck(frequency: float, length: float, brightness: float = 1.0) -> np.ndarray:
    t = seconds(length)
    out = np.zeros(len(t))
    for harmonic in range(1, 9):
        out += (np.sin(2 * np.pi * frequency * harmonic * t) / harmonic ** (1.35 / brightness)
                * np.exp(-t * (2.6 + harmonic * 2.4)))
    return out * np.minimum(1, t * 400)


def pad(frequencies: list[float], length: float) -> np.ndarray:
    t = seconds(length)
    out = np.zeros(len(t))
    for frequency in frequencies:
        for detune in (-0.004, 0.0, 0.005):
            out += signal.sawtooth(2 * np.pi * frequency * (1 + detune) * t, 0.5)
    attack, release = min(0.8, length / 3), min(1.2, length / 3)
    envelope = np.minimum(1, t / attack) * np.minimum(1, (length - t) / release)
    return band(out, None, 1500) * envelope / len(frequencies)


def bass(frequency: float, length: float) -> np.ndarray:
    t = seconds(length)
    return ((np.sin(2 * np.pi * frequency * t) + 0.3 * np.sin(4 * np.pi * frequency * t))
            * np.minimum(1, t * 120) * np.exp(-t * 3.2))


def kick() -> np.ndarray:
    return sweep(118, 44, 0.22, 0.4) * decay(0.22, 17)


def hat(seed: int, length: float = 0.04) -> np.ndarray:
    return band(noise(length, seed), 7500, None) * decay(length, 110)


def shaker(seed: int) -> np.ndarray:
    return band(noise(0.07, seed), 4500, 10000) * bell_curve(0.07, 0.022, 0.016)


def clap(seed: int) -> np.ndarray:
    out = np.zeros(int(0.16 * SR))
    for index, at in enumerate((0.0, 0.011, 0.023)):
        place(out, band(noise(0.12, seed + index), 900, 3400) * decay(0.12, 38), at, 0.7)
    return out


def loop(mix: np.ndarray, length: float) -> np.ndarray:
    """Fold everything that rings past the loop point back onto the start: a seamless loop."""
    size = int(length * SR)
    out = mix[:, :size].copy()
    tail = mix[:, size:size * 2]
    out[:, :tail.shape[1]] += tail
    return out


def stereo(length: float) -> np.ndarray:
    return np.zeros((2, int(length * SR)))


def put(mix: np.ndarray, sound: np.ndarray, at: float, gain: float, pan: float = 0.0) -> None:
    start = int(at * SR)
    end = min(mix.shape[1], start + len(sound))
    if end <= start:
        return
    left, right = np.sqrt(0.5 * (1 - pan)), np.sqrt(0.5 * (1 + pan))
    mix[0, start:end] += sound[:end - start] * gain * left
    mix[1, start:end] += sound[:end - start] * gain * right


def bed(tempo: float, bars: int, chords: list[tuple[str, list[str]]], *, arp: list[int], arp_gain: float,
        kick_beats: tuple[float, ...], hat_step: float, clap_beats: tuple[float, ...] = (),
        shaker_on: bool = False, pad_gain: float = 0.18, bright: float = 1.0, wet: float = 0.2,
        melody: list[tuple[int, float, str]] | None = None) -> np.ndarray:
    beat = 60 / tempo
    bar = beat * 4
    length = bar * bars
    mix = stereo(length * 2 + 4)
    for index in range(bars):
        root, tones = chords[(index // 2) % len(chords)]
        start = index * bar
        if index % 2 == 0:
            put(mix, pad([note(t) for t in tones[:4]], bar * 2 + 0.6), start, pad_gain)
        for step, degree in enumerate(arp):
            if degree < 0:
                continue
            tone = tones[degree % len(tones)]
            accent = 1.0 if step % 4 == 0 else 0.72
            put(mix, pluck(note(tone), beat * 1.6, bright), start + step * bar / len(arp),
                arp_gain * accent, pan=0.35 * (-1) ** step)
        for position in (0.0, 2.5):
            put(mix, bass(note(root), beat * 1.4), start + position * beat, 0.3)
        for position in kick_beats:
            put(mix, kick(), start + position * beat, 0.36)
        for position in clap_beats:
            put(mix, clap(index * 7 + int(position)), start + position * beat, 0.22)
        steps = int(4 / hat_step)
        for step in range(steps):
            off = step % 2 == 1
            put(mix, hat(index * 31 + step), start + step * hat_step * beat, 0.05 if off else 0.03,
                pan=0.25)
            if shaker_on:
                put(mix, shaker(index * 17 + step), start + step * hat_step * beat, 0.05 if off else 0.03,
                    pan=-0.3)
    for index, position, name in melody or []:
        put(mix, pluck(note(name), beat * 3, 1.3), index * bar + position * beat, 0.2, pan=-0.15)
    size = int(length * SR)
    wet_mix = np.vstack([reverb(mix[channel, :size + SR * 2], 1.6, wet, 3 + channel) for channel in range(2)])
    padded = np.zeros((2, size * 2))
    padded[:, :min(size * 2, wet_mix.shape[1])] = wet_mix[:, :size * 2]
    return band(loop(padded, length), 38, None)


BEDS = {
    "counting_house": {
        "meaning": "Main curious bed, 100 BPM in A minor. Default under explanation.",
        "build": lambda: bed(100, 16, [("A2", ["A3", "C4", "E4", "B4"]), ("F2", ["F3", "A3", "C4", "E4"]),
                                       ("C2", ["C4", "E4", "G4", "D5"]), ("G2", ["G3", "B3", "D4", "A4"])],
                             arp=[0, 2, 1, 3, 2, 1, 3, 2], arp_gain=0.2, kick_beats=(0, 2.5), hat_step=0.5,
                             shaker_on=True,
                             melody=[(3, 2, "E5"), (7, 2, "D5"), (11, 1, "G5"), (11, 3, "E5"), (15, 2, "B4")]),
    },
    "fine_print": {
        "meaning": "Tension bed, 84 BPM in D minor. Use while the catch is being uncovered.",
        "build": lambda: bed(84, 12, [("D2", ["D3", "F3", "A3", "E4"]), ("Bb1", ["Bb2", "D3", "F3", "A3"]),
                                      ("G2", ["G3", "Bb3", "D4", "F4"])],
                             arp=[0, -1, 3, -1, 2, -1, -1, 1], arp_gain=0.16, kick_beats=(0,), hat_step=0.5,
                             pad_gain=0.26, bright=0.8, wet=0.3,
                             melody=[(1, 3, "A4"), (5, 2, "F4"), (9, 3, "E5")]),
    },
    "payday": {
        "meaning": "Upbeat reveal bed, 112 BPM in C major. Use for the payoff and the fix.",
        "build": lambda: bed(112, 16, [("C2", ["C4", "E4", "G4", "D5"]), ("A2", ["A3", "C4", "E4", "B4"]),
                                       ("F2", ["F3", "A3", "C4", "G4"]), ("G2", ["G3", "B3", "D4", "A4"])],
                             arp=[0, 2, 3, 2, 1, 2, 3, 1], arp_gain=0.22, kick_beats=(0, 1, 2, 3), hat_step=0.5,
                             clap_beats=(1, 3), shaker_on=True, bright=1.2,
                             melody=[(2, 0, "G5"), (6, 0, "E5"), (10, 0, "A5"), (14, 0, "D5")]),
    },
    "closing_time": {
        "meaning": "Gentle outro bed, 92 BPM in F major. Use under the end card.",
        "build": lambda: bed(92, 8, [("F2", ["F3", "A3", "C4", "G4"]), ("D2", ["D3", "F3", "A3", "E4"]),
                                     ("Bb1", ["Bb2", "D3", "F3", "C4"]), ("C2", ["C3", "E3", "G3", "D4"])],
                             arp=[0, 1, 2, 3], arp_gain=0.2, kick_beats=(), hat_step=1.0, pad_gain=0.24,
                             wet=0.3),
    },
}

EFFECTS = {
    "pop_1": ("Popcorn pop, low. Element appears.", lambda: widen(pop(1, 520))),
    "pop_2": ("Popcorn pop, mid. Element appears.", lambda: widen(pop(2, 640))),
    "pop_3": ("Popcorn pop, high. Element appears.", lambda: widen(pop(3, 760))),
    "whoosh_short": ("Fast transition between two shots.", lambda: widen(whoosh(0.38, 4))),
    "whoosh_long": ("Slow transition into a new chapter.", lambda: widen(whoosh(0.85, 5), 0.0011)),
    "tick": ("Single tick. One list item, one step.", lambda: widen(tick())),
    "count_up_1s": ("Number counting up for 1 s, ends on a chime.", lambda: widen(count_up(1.0))),
    "count_up_2s": ("Number counting up for 2 s, ends on a chime.", lambda: widen(count_up(2.0))),
    "cash_register": ("Ka-ching. A price lands, a sale, the reveal of who earns.", lambda: widen(reverb(cash_register(), 0.7, 0.12))),
    "coin_clink": ("One coin. A small amount added.", lambda: widen(coin_clink(8))),
    "coin_drop": ("Coin dropping and settling. Money leaving or arriving.", lambda: widen(coin_drop())),
    "receipt_print": ("Receipt printing then tearing. A cost breakdown starts.", lambda: widen(receipt_print())),
    "stamp": ("Rubber stamp thud. A fact confirmed, a verdict.", lambda: widen(stamp())),
    "boom": ("Low impact. The single biggest reveal of a video.", lambda: widen(boom())),
    "riser": ("Two-second riser. Lead into a reveal, cut on the hit.", lambda: widen(riser())),
    "ding": ("Two-note chime. Correct, good news.", lambda: widen(reverb(chime(("E6", "B6"), 0.7), 0.8, 0.2))),
    "buzz": ("Short buzzer. Wrong, the myth.", lambda: widen(buzz())),
    "paper_swish": ("Paper moving. A card or receipt slides in.", lambda: widen(paper_swish(6))),
    "type_key_1": ("Typewriter key. Text typed on screen.", lambda: widen(type_key(1))),
    "type_key_2": ("Typewriter key, variant.", lambda: widen(type_key(2))),
    "type_key_3": ("Typewriter key, variant.", lambda: widen(type_key(3))),
    "chirp_up": ("Quick rise. Something grows or opens.", lambda: widen(chirp(True))),
    "chirp_down": ("Quick fall. Something shrinks or closes.", lambda: widen(chirp(False))),
    "note_1": ("Marimba A4. First item of a sequence.", lambda: widen(marimba("A4"))),
    "note_2": ("Marimba C5. Second item.", lambda: widen(marimba("C5"))),
    "note_3": ("Marimba D5. Third item.", lambda: widen(marimba("D5"))),
    "note_4": ("Marimba E5. Fourth item.", lambda: widen(marimba("E5"))),
    "note_5": ("Marimba G5. Fifth item.", lambda: widen(marimba("G5"))),
    "heartbeat": ("Two low thumps. Suspense before the catch.", lambda: widen(heartbeat())),
    "sting_question": ("Rising two-note question. Ends the hook.", lambda: widen(reverb(
        np.concatenate([marimba("E5", 0.35)[:int(0.16 * SR)], marimba("B5", 0.7)]), 1.0, 0.25))),
    "sting_reveal": ("Chord hit. The answer lands.", lambda: widen(reverb(sum(
        np.pad(pluck(note(n), 1.6, 1.3), (0, 0)) * g for n, g in
        (("D2", 0.6), ("A3", 0.4), ("D4", 0.4), ("F#4", 0.35), ("E5", 0.25))), 1.4, 0.28))),
    "logo_sting": ("Audio logo: three pops, register bell, warm chord. Opens every video.", lambda: widen(logo_sting())),
}


def main() -> None:
    for folder in ("sfx", "music"):
        (AUDIO / folder).mkdir(parents=True, exist_ok=True)
    manifest = {"sample_rate": SR, "sfx": {}, "music": {}}
    for name, (meaning, build) in EFFECTS.items():
        data = finish(build())
        wavfile.write(AUDIO / "sfx" / f"{name}.wav", SR, (data * 32767).astype(np.int16))
        manifest["sfx"][name] = {"meaning": meaning, "file": f"audio/sfx/{name}.wav",
                                 "seconds": round(len(data) / SR, 3)}
    for name, spec in BEDS.items():
        data = spec["build"]()
        data = (data / np.abs(data).max() * 10 ** (-6 / 20)).T
        wavfile.write(AUDIO / "music" / f"{name}.wav", SR, (data * 32767).astype(np.int16))
        manifest["music"][name] = {"meaning": spec["meaning"], "file": f"audio/music/{name}.wav",
                                   "seconds": round(len(data) / SR, 3), "loop": True}
    (AUDIO / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(EFFECTS)} effects, {len(BEDS)} music beds -> {AUDIO}")


if __name__ == "__main__":
    main()
