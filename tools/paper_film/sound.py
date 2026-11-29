"""Original sound for Paper Diorama films: instruments, music moods, ambience beds and effects.

Provenance: every sound in this module is computed here, from sine oscillators, envelopes and seeded random
noise. There are no samples, no recordings, no loops and no melodies taken from anywhere else, so nothing
in a film's soundtrack carries a third-party copyright. The melodies are generated from scales by a seeded
random walk; they are not transcriptions of hymns or of any existing tune. Keep it that way: never add an
audio file to this library.

Only numpy and the standard library are used (ffmpeg is called for the voice chain at mix time).
"""

import math
import wave
from pathlib import Path

import numpy as np

RATE = 48_000


# ----------------------------------------------------------------------------- files

def read_wav(path):
    """A 16-bit WAV as float32, shape (samples, channels)."""
    with wave.open(str(path), "rb") as source:
        data = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
        return data.reshape(-1, source.getnchannels())


def write_wav(path, signal):
    signal = np.asarray(signal, dtype=np.float32)
    if signal.ndim == 1:
        signal = signal[:, None]
    with wave.open(str(path), "wb") as target:
        target.setparams((signal.shape[1], 2, RATE, 0, "NONE", "not compressed"))
        target.writeframes((np.clip(signal, -1, 1) * 32767).astype("<i2").tobytes())


# ----------------------------------------------------------------------------- building blocks

def hz(note):
    """Frequency of a MIDI note number (69 = A 440)."""
    return 440.0 * 2 ** ((note - 69) / 12)


def clock(seconds):
    return np.arange(int(round(seconds * RATE))) / RATE


def noise(seconds, low, high, seed, tilt=0.0):
    """Band-limited noise with unit RMS, shaped in the frequency domain. It loops seamlessly on its own length."""
    count = max(16, int(round(seconds * RATE)))
    generator = np.random.default_rng(seed)
    freqs = np.fft.rfftfreq(count, 1.0 / RATE)
    safe = np.maximum(freqs, 1.0)
    rise = np.clip((np.log2(safe / low) + 0.5), 0.0, 1.0)
    fall = np.clip((np.log2(high / safe) + 0.5), 0.0, 1.0)
    magnitude = (np.sin(rise * math.pi / 2) * np.sin(fall * math.pi / 2)) ** 2 * (safe / low) ** tilt
    magnitude[0] = 0.0
    spectrum = magnitude * np.exp(1j * generator.uniform(0.0, math.tau, len(freqs)))
    out = np.fft.irfft(spectrum, count)
    return (out / (np.sqrt(np.mean(out ** 2)) + 1e-12)).astype(np.float32)


def convolve(signal, kernel, block=1 << 18):
    """Overlap-add FFT convolution (the room reverb); output has the length of ``signal``."""
    size = 1
    while size < block + len(kernel):
        size *= 2
    response = np.fft.rfft(kernel, size)
    out = np.zeros(len(signal) + size, dtype=np.float64)
    for start in range(0, len(signal), block):
        piece = signal[start:start + block]
        out[start:start + size] += np.fft.irfft(np.fft.rfft(piece, size) * response, size)
    return out[:len(signal)].astype(np.float32)


def smooth_steps(values, seconds):
    """Moving average over ``seconds`` (for envelopes sampled at RATE)."""
    width = max(1, int(seconds * RATE))
    kernel = np.hanning(width + 2)[1:-1]
    return np.convolve(values, kernel / kernel.sum(), mode="same").astype(np.float32)


def place(bus, at, mono, pan=0.5, gain=1.0):
    """Add a mono sound to a stereo bus at ``at`` seconds. ``pan`` 0 = left, 1 = right."""
    start = int(round(at * RATE))
    if start >= len(bus) or start + len(mono) <= 0:
        return
    if start < 0:
        mono, start = mono[-start:], 0
    mono = mono[: len(bus) - start]
    bus[start:start + len(mono), 0] += mono * gain * math.sqrt(1 - pan)
    bus[start:start + len(mono), 1] += mono * gain * math.sqrt(pan)


# ----------------------------------------------------------------------------- instruments

def felt(note, seconds, velocity=0.6):
    """A soft felt-hammer key: a few gently inharmonic partials, each fading at its own pace."""
    t = clock(seconds)
    f = hz(note)
    out = np.zeros_like(t)
    for k, level in enumerate((1.0, 0.42, 0.20, 0.10, 0.05, 0.025), 1):
        partial = f * k * (1 + 0.00035 * k * k)
        if partial > 9000:
            break
        decay = (0.55 + 0.42 * k) * (1.0 + (note - 60) / 60)
        out += level * (velocity ** (0.6 + 0.25 * k)) * np.sin(math.tau * partial * t) * np.exp(-t * decay)
    return (out * (1 - np.exp(-t / 0.007)) * np.clip((seconds - t) / 0.35, 0, 1)).astype(np.float32)


def pad(note, seconds, attack=2.6, release=3.8, bright=0.35):
    """A warm bowed-glass voice: three slightly detuned players, slow swell, a little vibrato."""
    t = clock(seconds + release)
    f = hz(note)
    out = np.zeros_like(t)
    for cents, phase in ((-5.0, 0.3), (0.0, 1.1), (4.5, 2.6)):
        tune = f * 2 ** (cents / 1200)
        vibrato = 1 + 0.0014 * np.sin(math.tau * 4.6 * t + phase) * np.clip((t - 1.2) / 2.0, 0, 1)
        angle = math.tau * np.cumsum(tune * vibrato) / RATE + phase
        out += np.sin(angle) + bright * (0.5 * np.sin(2 * angle) + 0.22 * np.sin(3 * angle) + 0.10 * np.sin(4 * angle))
    envelope = np.clip(t / attack, 0, 1) ** 1.6 * np.clip((seconds + release - t) / release, 0, 1) ** 1.8
    return (out / 3 * envelope * (1 + 0.06 * np.sin(math.tau * 0.11 * t + f))).astype(np.float32)


def bell(note, seconds=5.0):
    """A small clear bell (hand bell, chime)."""
    t = clock(seconds)
    f = hz(note)
    out = np.zeros_like(t)
    for ratio, level, decay in ((1.0, 1.0, 0.9), (2.0, 0.35, 1.3), (2.76, 0.22, 1.7), (5.4, 0.08, 2.6)):
        out += level * np.sin(math.tau * f * ratio * t) * np.exp(-t * decay)
    return (out * (1 - np.exp(-t / 0.004)) * np.clip((seconds - t) / 0.6, 0, 1)).astype(np.float32)


def pluck(note, seconds=3.0, velocity=0.6):
    """A plucked string: lyre, harp, kinnor. Bright at the start, each harmonic dying faster than the one below."""
    t = clock(seconds)
    f = hz(note)
    out = np.zeros_like(t)
    for k in range(1, 12):
        if f * k > 10000:
            break
        out += (velocity ** (0.4 + 0.12 * k)) / k * np.sin(math.tau * f * k * (1 + 0.0002 * k * k) * t + 0.4 * k) \
            * np.exp(-t * (1.1 + 0.55 * k))
    return (out * (1 - np.exp(-t / 0.0015)) * np.clip((seconds - t) / 0.2, 0, 1) * 0.8).astype(np.float32)


def flute(note, seconds, breath=0.12, seed=1):
    """A wooden pipe: an almost pure tone with slow vibrato and a little air (the shepherd's pipe)."""
    t = clock(seconds)
    f = hz(note)
    vibrato = 1 + 0.004 * np.sin(math.tau * 5.1 * t) * np.clip((t - 0.25) / 0.5, 0, 1)
    angle = math.tau * np.cumsum(f * vibrato) / RATE
    tone = np.sin(angle) + 0.18 * np.sin(2 * angle) + 0.05 * np.sin(3 * angle)
    air = noise(seconds, f * 1.5, min(9000.0, f * 6), seed)[: len(t)] * breath
    envelope = np.clip(t / 0.09, 0, 1) * np.clip((seconds - t) / 0.22, 0, 1)
    return ((tone * 0.8 + air) * envelope).astype(np.float32)


def voices(note, seconds, attack=1.8, release=3.0, vowel="ah"):
    """A wordless choir tone: harmonics weighted by the formants of an open vowel. No words, no recorded voice."""
    formants = {"ah": ((730, 1.0), (1090, 0.5), (2440, 0.18)), "oo": ((320, 1.0), (800, 0.3), (2300, 0.08))}[vowel]
    t = clock(seconds + release)
    f = hz(note)
    out = np.zeros_like(t)
    for cents, phase in ((-7.0, 0.2), (0.0, 1.4), (6.0, 2.9), (11.0, 4.1)):
        tune = f * 2 ** (cents / 1200)
        vibrato = 1 + 0.0035 * np.sin(math.tau * (5.0 + 0.3 * phase) * t + phase) * np.clip((t - 0.6) / 1.5, 0, 1)
        angle = math.tau * np.cumsum(tune * vibrato) / RATE + phase
        for k in range(1, 22):
            partial = tune * k
            if partial > 6000:
                break
            level = sum(gain * math.exp(-((partial - centre) / (centre * 0.22)) ** 2) for centre, gain in formants) + 0.05 / k
            out += level / k ** 0.5 * np.sin(k * angle)
    envelope = np.clip(t / attack, 0, 1) ** 1.5 * np.clip((seconds + release - t) / release, 0, 1) ** 1.6
    return (out / 4.5 * envelope).astype(np.float32)


def drum(seconds=1.2, pitch=58.0, seed=3):
    """A frame drum stroke: a falling low tone with a short skin noise."""
    t = clock(seconds)
    tone = np.sin(math.tau * np.cumsum(pitch * (1 + 0.9 * np.exp(-t * 28))) / RATE) * np.exp(-t * 5.5)
    skin = noise(seconds, 180, 2400, seed)[: len(t)] * np.exp(-t * 34) * 0.4
    return ((tone + skin) * (1 - np.exp(-t / 0.002))).astype(np.float32)


def horn(seconds=2.8, note=53, seed=2):
    """A ram's horn call: a rough brassy tone that leaps up a fifth, like a shofar blast."""
    t = clock(seconds)
    leap = np.clip((t - seconds * 0.38) / 0.09, 0, 1)
    f = hz(note) * 2 ** (7 * leap / 12)
    wobble = 1 + 0.006 * np.sin(math.tau * 6.3 * t) + 0.004 * noise(seconds, 2, 14, seed)[: len(t)]
    angle = math.tau * np.cumsum(f * wobble) / RATE
    out = sum(np.sin(k * angle) / k ** 0.9 for k in range(1, 9))
    envelope = np.clip(t / 0.12, 0, 1) * np.clip((seconds - t) / 0.3, 0, 1) * (0.75 + 0.25 * leap)
    return (out / 2.6 * envelope).astype(np.float32)


def air(seconds, low, high, attack, release, seed):
    """Breath of filtered noise for light and wind."""
    t = clock(seconds)
    envelope = np.clip(t / attack, 0, 1) ** 2 * np.clip((seconds - t) / release, 0, 1) ** 2
    return (noise(seconds, low, high, seed)[: len(t)] * envelope).astype(np.float32)


# ----------------------------------------------------------------------------- effects (mono, a few seconds each)

def _thunder(seed=1):
    seconds = 5.5
    t = clock(seconds)
    roll = noise(seconds, 28, 160, seed)[: len(t)] * (np.exp(-t * 0.9) * (0.6 + 0.4 * np.sin(math.tau * 1.7 * t + seed) ** 2))
    crack = noise(seconds, 300, 3500, seed + 1)[: len(t)] * np.exp(-t * 9) * 0.5
    return ((roll * 1.2 + crack) * np.clip(t / 0.03, 0, 1)).astype(np.float32)


def _rumble(seed=1):
    seconds = 3.6
    t = clock(seconds)
    return (noise(seconds, 22, 90, seed)[: len(t)] * np.clip(t / 0.5, 0, 1) * np.clip((seconds - t) / 1.6, 0, 1) ** 1.5).astype(np.float32)


def _stone(seed=1):
    seconds = 2.6
    t = clock(seconds)
    grind = noise(seconds, 70, 700, seed)[: len(t)] * (0.55 + 0.45 * np.abs(noise(seconds, 6, 22, seed + 2)[: len(t)]))
    return (grind * np.clip(t / 0.3, 0, 1) * np.clip((seconds - t) / 0.8, 0, 1) * 0.8).astype(np.float32)


def _whoosh(seed=1):
    seconds = 1.6
    t = clock(seconds)
    sweep = np.clip(t / seconds, 0, 1)
    out = sum(noise(seconds, low, high, seed + k)[: len(t)] * np.exp(-((sweep - centre) / 0.22) ** 2)
              for k, (low, high, centre) in enumerate(((250, 900, 0.2), (700, 2600, 0.5), (1800, 6000, 0.8))))
    return (out * np.sin(math.pi * sweep) ** 1.5 * 0.6).astype(np.float32)


def _splash(seed=1):
    seconds = 1.4
    t = clock(seconds)
    return ((noise(seconds, 900, 8000, seed)[: len(t)] * np.exp(-t * 5.0) + noise(seconds, 120, 600, seed + 1)[: len(t)] * np.exp(-t * 9.0) * 0.8)
            * np.clip(t / 0.01, 0, 1) * 0.7).astype(np.float32)


def _shimmer(seed=1):
    generator = np.random.default_rng(seed)
    seconds = 3.2
    out = np.zeros(int(seconds * RATE), dtype=np.float32)
    for k, note in enumerate(generator.choice([86, 88, 90, 93, 95, 98], size=7)):
        tone = bell(int(note), 2.2) * (0.5 + 0.5 * generator.random())
        start = int((0.05 + 0.11 * k + 0.05 * generator.random()) * RATE)
        out[start:start + len(tone)] += tone[: len(out) - start]
    return out * 0.5


def _church_bell(seed=1):
    seconds = 6.0
    t = clock(seconds)
    f = hz(55)
    out = sum(level * np.sin(math.tau * f * ratio * t + ratio) * np.exp(-t * decay)
              for ratio, level, decay in ((0.5, 0.5, 0.35), (1.0, 1.0, 0.5), (1.19, 0.5, 0.7), (1.5, 0.35, 0.9), (2.0, 0.4, 1.1),
                                          (2.51, 0.2, 1.6), (3.0, 0.12, 2.2)))
    return (out / 2.4 * (1 - np.exp(-t / 0.003)) * np.clip((seconds - t) / 1.0, 0, 1)).astype(np.float32)


def _door(seed=1):
    seconds = 0.45
    t = clock(seconds)
    return ((np.sin(math.tau * 140 * t) * np.exp(-t * 26) + noise(seconds, 250, 1800, seed)[: len(t)] * np.exp(-t * 55) * 0.5)
            * (1 - np.exp(-t / 0.0015))).astype(np.float32)


def _chains(seed=1):
    generator = np.random.default_rng(seed)
    seconds = 1.6
    out = np.zeros(int(seconds * RATE), dtype=np.float32)
    for _ in range(14):
        t = clock(0.22)
        base = generator.uniform(1800, 4200)
        clink = sum(np.sin(math.tau * base * ratio * t) / (i + 1) for i, ratio in enumerate((1.0, 1.47, 2.09, 2.83))) * np.exp(-t * 38)
        start = int(generator.uniform(0.0, 1.2) ** 1.4 * RATE)
        out[start:start + len(clink)] += (clink * generator.uniform(0.3, 1.0))[: len(out) - start]
    return out * 0.35


def _crackle(seed=1, seconds=4.0):
    generator = np.random.default_rng(seed)
    out = np.zeros(int(seconds * RATE), dtype=np.float32)
    moment = 0.0
    while moment < seconds - 0.05:
        moment += generator.exponential(0.16)
        length = int(generator.uniform(0.004, 0.02) * RATE)
        start = int(moment * RATE)
        if start + length < len(out):
            out[start:start + length] += generator.standard_normal(length) * np.exp(-np.arange(length) / (length / 4.0)) * generator.uniform(0.2, 1.0)
    bed = noise(seconds, 150, 900, seed + 5)[: len(out)] * 0.06
    t = clock(seconds)[: len(out)]
    return ((out * 0.5 + bed) * np.clip(t / 0.3, 0, 1) * np.clip((seconds - t) / 0.6, 0, 1)).astype(np.float32)


def _swell(seed=1):
    out = pad(62, 2.6, attack=2.2, release=2.6, bright=0.5) + 0.7 * pad(69, 2.6, attack=2.4, release=2.6, bright=0.5) \
        + 0.5 * pad(74, 2.6, attack=2.6, release=2.6, bright=0.6)
    breath = air(len(out) / RATE, 2500, 10000, 2.2, 2.4, seed)
    return (out * 0.5 + breath[: len(out)] * 0.12).astype(np.float32)


def _choir(seed=1):
    out = voices(62, 3.4) + 0.8 * voices(66, 3.4) + 0.8 * voices(69, 3.4) + 0.5 * voices(74, 3.4, vowel="oo")
    return (out * 0.42).astype(np.float32)


def _heartbeat(seed=1):
    seconds = 1.5
    out = np.zeros(int(seconds * RATE), dtype=np.float32)
    for start, level in ((0.0, 1.0), (0.28, 0.7), (0.9, 1.0), (1.18, 0.7)):
        t = clock(0.3)
        beat = np.sin(math.tau * np.cumsum(52 * (1 + 0.6 * np.exp(-t * 30))) / RATE) * np.exp(-t * 16) * level
        at = int(start * RATE)
        out[at:at + len(beat)] += beat[: len(out) - at]
    return out * 0.8


def _harp_gliss(seed=1):
    seconds = 3.4
    out = np.zeros(int(seconds * RATE), dtype=np.float32)
    for k, note in enumerate((50, 57, 62, 66, 69, 74, 78, 81, 86)):
        tone = pluck(note, 2.4, 0.55)
        start = int(0.085 * k * RATE)
        out[start:start + len(tone)] += tone[: len(out) - start]
    return out * 0.5


def _drop(seed=1):
    seconds = 0.9
    t = clock(seconds)
    return ((np.sin(math.tau * np.cumsum(70 * (1 + 0.8 * np.exp(-t * 22))) / RATE) * np.exp(-t * 7.5)
             + noise(seconds, 90, 900, seed)[: len(t)] * np.exp(-t * 16) * 0.5) * (1 - np.exp(-t / 0.002))).astype(np.float32)


def _shofar(seed=1):
    return horn(2.8, 53, seed) * 0.55


def _drum(seed=1):
    out = np.zeros(int(2.4 * RATE), dtype=np.float32)
    for start, level in ((0.0, 1.0), (0.62, 0.6), (0.93, 0.6), (1.24, 0.9)):
        stroke = drum(1.1, 58.0, seed) * level
        at = int(start * RATE)
        out[at:at + len(stroke)] += stroke[: len(out) - at]
    return out * 0.7


EFFECTS = {
    "thunder": (_thunder, 0.5, "A roll of thunder with a short crack: Sinai, storms, the sixth hour."),
    "rumble": (_rumble, 0.4, "The ground shaking: an earthquake, the sea opening, walls about to fall."),
    "stone": (_stone, 0.35, "Stone grinding on stone: the tomb is opened."),
    "whoosh": (_whoosh, 0.3, "A rush of air: wings, a mighty wind, something flying past."),
    "splash": (_splash, 0.35, "Water breaking: a net, a baptism, the sea falling back."),
    "shimmer": (_shimmer, 0.22, "A scatter of tiny bells: a quiet miracle (bread multiplies, a healing)."),
    "bell": (_church_bell, 0.3, "One stroke of a church bell."),
    "door": (_door, 0.4, "One knock on a wooden door (use two in a row)."),
    "chains": (_chains, 0.25, "Iron links falling to a stone floor."),
    "crackle": (_crackle, 0.3, "Four seconds of fire close by."),
    "swell": (_swell, 0.3, "Light arriving: a held chord that opens with a breath of air."),
    "choir": (_choir, 0.22, "A wordless chord of voices (no text is sung)."),
    "heartbeat": (_heartbeat, 0.35, "Two slow heartbeats."),
    "harp_gliss": (_harp_gliss, 0.3, "A rising run on a plucked harp: David, a psalm, a blessing."),
    "drop": (_drop, 0.45, "A heavy thing lands: a giant falls, a stone, a coin in the chest."),
    "shofar": (_shofar, 0.3, "A ram's horn blast."),
    "drum": (_drum, 0.35, "Four strokes on a frame drum."),
}


def effect(name, seed=1):
    """The mono signal of a named effect, levelled to the peak listed in EFFECTS so it sits under the voice."""
    if name not in EFFECTS:
        raise KeyError(f"unknown sound effect {name!r}; choose one of {', '.join(sorted(EFFECTS))}")
    build, peak, _ = EFFECTS[name]
    signal = build(seed)
    return (signal * (peak / (float(np.abs(signal).max()) + 1e-9))).astype(np.float32)


# ----------------------------------------------------------------------------- ambience beds (stereo loops)

def _slow(count, period, seed, floor=0.5):
    """A slowly breathing gain curve that loops on ``count`` samples."""
    cycles = max(1, round(count / RATE / period))
    t = np.arange(count) / count
    return floor + (1 - floor) * (0.5 + 0.5 * np.sin(math.tau * (cycles * t + seed * 0.37))) * (0.6 + 0.4 * np.sin(math.tau * (2 * cycles + 1) * t + seed))


def _bed_layers(name, seconds, seed):
    count = int(seconds * RATE)
    wind = lambda low, high, gain, period, s: noise(seconds, low, high, seed + s) * _slow(count, period, s) * gain
    if name == "wind":
        return wind(90, 520, 0.05, 9.0, 1) + wind(300, 1400, 0.012, 5.0, 2)
    if name == "desert":
        return wind(200, 1800, 0.03, 7.0, 1) + wind(1500, 6000, 0.006, 4.0, 2)
    if name == "night":
        out = wind(90, 420, 0.028, 11.0, 1)
        t = np.arange(count) / RATE
        generator = np.random.default_rng(seed + 9)
        for _ in range(int(seconds / 3.2)):      # far crickets: short trains of soft high pulses
            start, pitch = generator.uniform(0, seconds - 1.2), generator.uniform(3900, 4700)
            window = np.clip((t - start) / 0.05, 0, 1) * np.clip((start + 0.9 - t) / 0.05, 0, 1)
            out += np.sin(math.tau * pitch * t) * (0.5 + 0.5 * np.sign(np.sin(math.tau * 31 * t))) * window * 0.0035
        return out
    if name == "day":
        out = wind(150, 900, 0.018, 8.0, 1)
        t = np.arange(count) / RATE
        generator = np.random.default_rng(seed + 4)
        for _ in range(int(seconds / 1.7)):      # small birds: quick rising chirps
            start, pitch = generator.uniform(0, seconds - 0.4), generator.uniform(2600, 4600)
            window = np.clip((t - start) / 0.01, 0, 1) * np.clip((start + 0.12 - t) / 0.05, 0, 1)
            out += np.sin(math.tau * (pitch * t + 900 * (t - start) ** 2 * 6)) * window * generator.uniform(0.004, 0.011)
        return out
    if name == "sea":
        surf = noise(seconds, 180, 2600, seed + 1) * (0.25 + 0.75 * np.clip(np.sin(math.tau * np.arange(count) / count * max(1, round(seconds / 6.5))), 0, 1) ** 2)
        return surf * 0.05 + wind(60, 300, 0.03, 9.0, 2)
    if name == "river":
        return noise(seconds, 500, 5000, seed + 1) * (0.6 + 0.4 * np.abs(noise(seconds, 3, 14, seed + 2))) * 0.022 + wind(120, 500, 0.012, 9.0, 3)
    if name == "rain":
        return noise(seconds, 1200, 9000, seed + 1) * 0.03 + noise(seconds, 200, 900, seed + 2) * 0.02
    if name == "storm":
        return noise(seconds, 1000, 9000, seed + 1) * 0.034 + wind(60, 500, 0.085, 5.0, 2) + wind(400, 1800, 0.03, 3.0, 3)
    if name == "fire":
        loop = _crackle(seed + 1, seconds)[:count]
        return np.pad(loop, (0, count - len(loop))) * 0.5 + wind(90, 420, 0.016, 10.0, 2)
    if name == "room":
        return noise(seconds, 50, 240, seed + 1) * 0.012
    if name == "crowd":
        murmur = noise(seconds, 180, 900, seed + 1) * (0.45 + 0.55 * np.abs(noise(seconds, 1.5, 6, seed + 2)))
        return murmur * 0.03 + noise(seconds, 900, 2600, seed + 3) * (0.3 + 0.7 * np.abs(noise(seconds, 2, 7, seed + 4))) * 0.008
    if name == "heaven":
        return noise(seconds, 2500, 11000, seed + 1) * _slow(count, 8.0, 1) * 0.008 + wind(120, 400, 0.008, 12.0, 2)
    raise KeyError(f"unknown ambience bed {name!r}; choose one of {', '.join(sorted(BEDS))}")


BEDS = {
    "wind": "Open country wind, low and slow.", "desert": "Dry, thin wind over sand.",
    "night": "Night air with far crickets.", "day": "Daylight air with a few small birds.",
    "sea": "Slow surf on a lake shore.", "river": "A stream running over stones.", "rain": "Steady rain.",
    "storm": "Rain and heavy wind (add 'thunder' effects yourself).", "fire": "A fire burning close by.",
    "room": "A quiet indoor room tone.", "crowd": "A wordless murmur of many people.",
    "heaven": "A faint high shimmer of air.",
}
_BED_CACHE = {}


def bed(name, seconds, seed=1):
    """Stereo ambience of any length: a 24 s seamless loop repeated, slightly different left and right."""
    key = (name, seed)
    if key not in _BED_CACHE:
        left, right = _bed_layers(name, 24.0, seed * 10 + 1), _bed_layers(name, 24.0, seed * 10 + 2)
        _BED_CACHE[key] = np.stack([left, 0.6 * right + 0.4 * left], axis=1).astype(np.float32)
    loop = _BED_CACHE[key]
    count = int(round(seconds * RATE))
    return np.tile(loop, (count // len(loop) + 1, 1))[:count]


# ----------------------------------------------------------------------------- music moods

# mood: (scale degrees of the key as MIDI notes, chord roots as indexes into the scale, seconds per chord,
#        instruments, loudness)
MOODS = {
    "wonder": {"scale": (62, 64, 66, 69, 71), "chords": ((50, 57, 64, 66, 69), (43, 50, 59, 62, 67), (47, 54, 62, 66, 69)),
               "bar": 7.5, "tune": "felt", "extras": ("bell",), "text": "Open, bright and still: a miracle seen for the first time."},
    "peace": {"scale": (62, 64, 66, 69, 71), "chords": ((50, 57, 62, 66, 69), (43, 50, 59, 62, 66)), "bar": 9.0, "tune": "felt",
              "extras": (), "text": "A slow lullaby in D: green pastures, the manger, rest."},
    "prayer": {"scale": (57, 60, 62, 64, 67), "chords": ((45, 52, 60, 64), (41, 53, 57, 60), (43, 50, 59, 62)), "bar": 9.5, "tune": None,
               "extras": ("voices",), "text": "Low held chords and a wordless choir, almost no movement."},
    "glory": {"scale": (62, 66, 69, 74, 78), "chords": ((50, 57, 64, 66, 69), (43, 50, 59, 62, 67), (45, 52, 62, 64, 69), (50, 57, 66, 69, 74)),
              "bar": 6.5, "tune": "felt", "extras": ("bell", "voices", "air"), "text": "Full, rising chords with bells: heaven opens."},
    "sorrow": {"scale": (57, 59, 60, 64, 65), "chords": ((45, 52, 57, 60, 64), (41, 48, 57, 60, 65), (40, 52, 56, 59, 64)), "bar": 9.0,
               "tune": "flute", "extras": (), "text": "A minor: one lonely pipe over dark chords (the cross, exile, loss)."},
    "tension": {"scale": (50, 51, 55, 57, 58), "chords": ((38, 45, 50, 51), (39, 46, 51, 55), (38, 44, 50, 53)), "bar": 6.0, "tune": None,
                "extras": ("drum", "low"), "text": "Low unsettled drones and a slow drum: danger, judgment, the storm."},
    "journey": {"scale": (62, 64, 66, 69, 71), "chords": ((50, 57, 62, 66), (50, 57, 62, 69), (43, 55, 62, 67), (45, 57, 61, 69)), "bar": 3.4,
                "tune": "walk", "extras": (), "text": "A steady walking figure on soft keys: the road, the exodus, pilgrims."},
    "joy": {"scale": (67, 69, 71, 74, 76), "chords": ((43, 55, 59, 62, 67), (48, 55, 60, 64, 67), (50, 57, 62, 66, 69)), "bar": 4.5,
            "tune": "pluck", "extras": ("bell",), "text": "G major on plucked strings: a homecoming, a wedding, Easter morning."},
    "mystery": {"scale": (62, 63, 67, 69, 70), "chords": ((38, 50, 57, 62, 63), (39, 51, 58, 62, 67)), "bar": 10.0, "tune": "bell",
                "extras": ("air",), "text": "Sparse high bells over a deep held note: a vision, a dream, the unseen."},
    "dawn": {"scale": (60, 62, 64, 67, 69), "chords": ((48, 55, 60, 64, 67), (41, 53, 57, 60, 65), (43, 55, 59, 62, 67), (48, 55, 64, 67, 72)),
             "bar": 7.0, "tune": "pluck", "extras": ("air",), "text": "C major warming slowly: morning, hope after grief."},
}


def mood(name, seconds, seed=1, gain=1.0):
    """An original stereo music cue of any length in the named mood. Deterministic for a given seed."""
    if name not in MOODS:
        raise KeyError(f"unknown music mood {name!r}; choose one of {', '.join(sorted(MOODS))}")
    spec = MOODS[name]
    generator = np.random.default_rng(1000 + seed * 17 + sum(map(ord, name)))
    total = int(round(seconds * RATE))
    bus = np.zeros((total + 8 * RATE, 2), dtype=np.float32)
    bars = max(1, int(round(seconds / spec["bar"])))
    bar = seconds / bars
    scale = spec["scale"]
    step = generator.integers(0, len(scale))
    for index in range(bars):
        start = index * bar
        chord = spec["chords"][index % len(spec["chords"])]
        last = index == bars - 1
        for i, note in enumerate(chord):
            place(bus, start + 0.07 * i, pad(note, max(1.5, bar - 1.0), attack=min(2.6, bar * 0.4), release=3.4, bright=0.3),
                  0.28 + 0.44 * i / max(1, len(chord) - 1), 0.5 / len(chord) ** 0.5)
        if "low" in spec["extras"]:
            place(bus, start, pad(chord[0] - 12, bar, attack=1.5, release=2.0, bright=0.6), 0.5, 0.35)
        if "voices" in spec["extras"] and index % 2 == 0:
            for i, note in enumerate(chord[1:4]):
                place(bus, start + 0.3, voices(note + 12, max(2.0, bar - 1.5), vowel="ah" if i else "oo"), 0.3 + 0.2 * i, 0.10)
        if "air" in spec["extras"]:
            place(bus, start, air(bar + 1.5, 3000, 10000, bar * 0.4, bar * 0.5, seed + index), 0.5, 0.02)
        if "bell" in spec["extras"] and index % 2 == 0:
            place(bus, start + 0.8, bell(scale[-1] + 12, 5.0), 0.62, 0.06)
        if "drum" in spec["extras"]:
            for beat in range(int(bar / 1.5)):
                place(bus, start + beat * 1.5, drum(1.1, 55.0, seed), 0.5, 0.22 if beat % 2 == 0 else 0.12)
        tune = spec["tune"]
        if tune == "walk":
            beat = bar / 6
            for k, note in enumerate((chord[0], chord[1], chord[2], chord[3], chord[2], chord[1])):
                place(bus, start + k * beat, felt(note, 2.4, 0.42 + 0.06 * (k == 0)), 0.35 + 0.05 * k, 0.42)
        elif tune:
            count = 2 if tune == "bell" else 4
            beat = bar / (count + 1)
            for k in range(count):
                if last and k == count - 1:
                    step = 0                      # come home to the first note of the scale
                else:
                    step = int(np.clip(step + generator.choice([-2, -1, -1, 1, 1, 2]), 0, len(scale) - 1))
                note = scale[step] + (12 if tune in ("bell", "pluck") else 0)
                length = beat * (2.0 if k == count - 1 else 1.0) + 2.5
                if tune == "felt":
                    tone, level = felt(note, length, 0.5), 0.5
                elif tune == "pluck":
                    tone, level = pluck(note, min(3.5, length), 0.6), 0.42
                elif tune == "flute":
                    tone, level = flute(note, beat * (1.8 if k == count - 1 else 0.95), seed=seed + k), 0.16
                else:
                    tone, level = bell(note, 5.0), 0.09
                place(bus, start + 0.6 + k * beat, tone, 0.4 + 0.2 * (step / max(1, len(scale) - 1)), level)
    bus = bus[:total]
    fade = int(min(2.5, seconds * 0.2) * RATE)
    bus[-fade:] *= (np.linspace(1, 0, fade) ** 2)[:, None]
    return bus * gain


def hall(seconds=3.2, seed=9):
    """The one soft room every cue is played in: a seeded decaying noise tail, stereo."""
    count = int(seconds * RATE)
    t = np.arange(count) / RATE
    tail = np.stack([noise(seconds, 180, 6500, seed + channel)[:count] for channel in (0, 1)], axis=1) * np.exp(-t * 2.1)[:, None]
    tail[: int(0.012 * RATE)] = 0
    return (tail / np.sqrt((tail ** 2).sum(axis=0))).astype(np.float32)


def reverb(bus, wet=0.42, dry=0.70):
    tail = hall()
    return dry * bus + wet * np.stack([convolve(bus[:, c], tail[:, c]) for c in (0, 1)], axis=1)


def duck(voice, depth=0.70):
    """Gain curve (one value per sample) that pulls the music back while the narrator speaks."""
    hop = RATE // 50
    usable = len(voice) // hop * hop
    level = np.sqrt((voice[:usable].reshape(-1, hop) ** 2).mean(axis=1))
    speaking = (level > 0.012).astype(np.float32)
    window = np.concatenate([np.linspace(0, 1, 18) ** 2, np.ones(4), np.linspace(1, 0, 70) ** 1.5])   # early lean, slow return
    held = np.clip(np.convolve(speaking, window / window.sum() * 3.0, mode="same"), 0, 1)
    curve = np.repeat(1.0 - depth * held, hop)
    return np.pad(curve, (0, len(voice) - len(curve)), constant_values=1.0).astype(np.float32)


def describe():
    """Everything a director can ask for, as text."""
    lines = ["Music moods:"] + [f"  {name:9s} {spec['text']}" for name, spec in MOODS.items()]
    lines += ["Ambience beds:"] + [f"  {name:9s} {text}" for name, text in BEDS.items()]
    lines += ["Effects:"] + [f"  {name:10s} {text}" for name, (_, _, text) in EFFECTS.items()]
    return "\n".join(lines)


def demo(folder, seconds=14.0):
    """Write one WAV per mood, bed and effect so a person can listen before choosing."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in MOODS:
        write_wav(folder / f"mood_{name}.wav", reverb(mood(name, seconds)) * 0.5)
    for name in BEDS:
        write_wav(folder / f"bed_{name}.wav", bed(name, 8.0) * 4.0)
    for name in EFFECTS:
        write_wav(folder / f"effect_{name}.wav", effect(name))
    return sorted(path.name for path in folder.glob("*.wav"))
