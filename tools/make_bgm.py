"""Makes assets/sounds/bgm.wav and fanfare.wav (finish jingle): an original 8-bit style loop (square-wave lead, triangle bass, noise hi-hat).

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




def fanfare(path):
    """assets/sounds/fanfare.wav: a short victory jingle (rising arpeggio, then a held chord) for the finish line."""
    notes = [("C5", 0.0, 0.14), ("E5", 0.14, 0.14), ("G5", 0.28, 0.14), ("C6", 0.42, 0.14), ("G5", 0.56, 0.14), ("C6", 0.70, 0.30)]
    out = np.zeros(int(3.0 * SR))
    for name, start, dur in notes:
        n, s = int(dur * SR), int(start * SR)
        out[s:s + n] += 0.35 * square(hz(midi(name)), n, 0.5) * envelope(n, decay_to=0.8)
    s = int(1.0 * SR)                                          # the held C major chord with a little shimmer
    n = int(1.8 * SR)
    for name in ("C5", "E5", "G5", "C6"):
        out[s:s + n] += 0.17 * square(hz(midi(name)), n, 0.25) * envelope(n, release=0.5, decay_to=0.5)
    out[s:s + n] += 0.25 * triangle(hz(midi("C3")), n) * envelope(n, release=0.5, decay_to=0.7)
    for k in range(8):                                         # sparkles
        n2, s2 = int(0.09 * SR), int((1.05 + 0.1 * k) * SR)
        out[s2:s2 + n2] += 0.12 * square(hz(midi("C7")) * (1 + 0.12 * (k % 3)), n2, 0.5) * np.linspace(1, 0, n2)
    out /= np.max(np.abs(out)) / 0.6
    pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("saved", path, f"{len(pcm) / SR:.1f} s")


def horn(path):
    """assets/sounds/horn.wav: a two-tone car horn (a short beep, then a longer one)."""
    out = np.zeros(int(0.9 * SR))
    for start, dur in ((0.0, 0.22), (0.3, 0.45)):
        n, s = int(dur * SR), int(start * SR)
        wave_ = 0.5 * square(392.0, n, 0.5) + 0.5 * square(494.0, n, 0.5)
        out[s:s + n] += 0.5 * wave_ * envelope(n, attack=0.01, release=0.05, decay_to=0.9)
    out /= np.max(np.abs(out)) / 0.6
    pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("saved", path, f"{len(pcm) / SR:.1f} s")


def chime(path):
    """assets/sounds/reward.wav: a bright coin-like two-note chime for a reward in the middle of the run."""
    out = np.zeros(int(0.7 * SR))
    for name, start, dur in (("E6", 0.0, 0.09), ("A6", 0.09, 0.5)):
        n, s = int(dur * SR), int(start * SR)
        out[s:s + n] += 0.45 * square(hz(midi(name)), n, 0.25) * envelope(n, attack=0.002, release=0.15, decay_to=0.2)
    out /= np.max(np.abs(out)) / 0.55
    pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("saved", path, f"{len(pcm) / SR:.1f} s")


if __name__ == "__main__":
    main()
    chime(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds", "reward.wav"))
    horn(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds", "horn.wav"))
    fanfare(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds", "fanfare.wav"))
