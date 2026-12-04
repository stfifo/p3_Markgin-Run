"""Makes assets/sounds/bgm.wav: an original 8-bit style loop (square-wave lead, triangle bass, noise hi-hat).

The tune is composed here, it is not taken from any game. 16 bars of 4/4 at 150 BPM (25.6 s),
in C major with the chords C G Am F. Run:  python tools/make_bgm.py   (needs numpy only)
"""
import os
import wave

import numpy as np

SR = 44100
BPM = 150
EIGHTH = 60.0 / BPM / 2                      # 0.2 s
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    """'E5' -> 76"""
    return 12 * (int(name[-1]) + 1) + NOTE[name[0]]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# lead melody: 8 eighth notes per bar, "_" is a rest
LEAD = """
E5 _ G5 E5 C5 _ D5 E5 | D5 _ B4 D5 G4 _ A4 B4 | C5 _ E5 C5 A4 _ B4 C5 | A4 C5 F5 _ E5 D5 C5 _
E5 _ G5 E5 C6 _ B5 G5 | A5 _ F5 D5 B4 _ D5 G5 | A5 G5 F5 E5 D5 C5 A4 C5 | D5 D5 _ B4 D5 _ G5 _
A4 C5 E5 A5 G5 E5 C5 E5 | F5 A5 C6 A5 F5 E5 D5 C5 | G5 E5 C5 E5 G5 _ E5 _ | B5 G5 D5 G5 B5 _ G5 _
C6 B5 A5 G5 E5 G5 A5 C6 | A5 F5 C5 F5 A5 G5 F5 E5 | D5 E5 F5 G5 A5 B5 D6 _ | C6 _ G5 _ E5 _ C5 _
"""
CHORDS = ["C", "G", "A", "F"] * 4
BASS_ROOT = {"C": "C3", "G": "G2", "A": "A2", "F": "F2"}


def square(freq, n, duty):
    t = np.arange(n) / SR
    return np.where((t * freq) % 1.0 < duty, 1.0, -1.0)


def triangle(freq, n):
    t = np.arange(n) / SR
    return 2 * np.abs(2 * ((t * freq) % 1.0) - 1) - 1


def envelope(n, attack=0.004, release=0.03, decay_to=0.55):
    e = np.linspace(1.0, decay_to, n)
    a = min(n, int(attack * SR))
    e[:a] *= np.linspace(0, 1, a)
    r = min(n, int(release * SR))
    e[n - r:] *= np.linspace(1, 0, r)
    return e


def render():
    bars = [b.split() for b in " | ".join(l for l in LEAD.strip().splitlines()).replace("\n", " ").split(" | ")]
    assert len(bars) == 16 and all(len(b) == 8 for b in bars), [len(b) for b in bars]
    n_eighth = int(EIGHTH * SR)
    out = np.zeros(16 * 8 * n_eighth)
    rng = np.random.default_rng(1)
    for bar, notes in enumerate(bars):
        chord = CHORDS[bar]
        for i, name in enumerate(notes):
            start = (bar * 8 + i) * n_eighth
            if name != "_":                                   # lead: square wave, a thinner pulse in the second half
                duty = 0.5 if bar < 8 else 0.25
                f = hz(midi(name))
                out[start:start + n_eighth] += 0.30 * square(f, n_eighth, duty) * envelope(n_eighth)
            if i % 2 == 0:                                    # bass: root on the beat, fifth after it (bouncy)
                root = midi(BASS_ROOT[chord]) + (7 if i % 4 == 2 else 0)
                n = 2 * n_eighth - int(0.03 * SR)
                out[start:start + n] += 0.38 * triangle(hz(root), n) * envelope(n, decay_to=0.8)[:n]
            if i % 2 == 1:                                    # hi-hat on the off-beats
                n = int(0.05 * SR)
                out[start:start + n] += 0.10 * rng.uniform(-1, 1, n) * np.linspace(1, 0, n)
    out /= np.max(np.abs(out)) / 0.55
    return out


def main():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds", "bgm.wav")
    pcm = (np.clip(render(), -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("saved", path, f"{len(pcm) / SR:.1f} s")


if __name__ == "__main__":
    main()
