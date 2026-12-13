"""The Thirteenth Bell — a symphonic riddle for CHIMERAX.

The first twelve tolls spell out the opening clarinet phrase. Each strike
falls twelve bars after the last. The thirteenth supplies the missing C.
Durations are in eighths. All pitches are concert pitch.
"""

from bisect import bisect_right
from fractions import Fraction
from random import Random

# Meter, quarter-note tempi. Rubato is applied inside bars after this outline.
# fmt: off
periods = [
    ("I. The question",        [8]*12,                [68, 72, 70, 56, 76, 80, 83, 75, 79, 81, 77, 66]),
    ("The answering sky",      [8]*10 + [6, 4],       [85, 88, 85, 78, 91, 94, 89, 81, 94, 101, 108, 99]),
    ("II. Catch the shadow",   [7,7,7,7,7,7,7,7,6,6,7,5], [136, 136, 136, 136, 140, 140, 140, 140, 144, 144, 146, 146]),
    ("Mirrors",                [7,7,6,6,7,7,6,6,7,7,5,5], [146, 146, 146, 146, 149, 149, 149, 149, 152, 152, 152, 142]),
    ("The iron choir",         [8]*10 + [6, 8],       [136, 136, 136, 136, 138, 138, 140, 140, 144, 144, 146, 114]),
    ("III. An empty theatre",  [6]*12,                [58, 60, 63, 56, 61, 64, 67, 59, 66, 68, 61, 51]),
    ("Light through glass",    [6]*12,                [66, 69, 71, 66, 73, 73, 70, 61, 64, 68, 76, 86]),
    ("IV. The dancers",        [6]*12,                [144, 147, 149, 144, 148, 151, 152, 146, 153, 154, 150, 135]),
    ("The dance unravels",     [6]*10 + [5, 5],       [150, 153, 156, 151, 157, 157, 158, 158, 160, 160, 162, 162]),
    ("V. The fall",            [10,10,8,8,10,10,8,8,7,7,6,8], [142, 142, 144, 144, 146, 146, 148, 148, 150, 150, 139, 86]),
    ("The sky opens",          [8]*12,                [68, 73, 78, 75, 83, 86, 88, 83, 88, 90, 93, 88]),
    ("The last question",      [8]*12,                [94, 96, 93, 88, 92, 88, 82, 61, 69, 66, 61, 48]),
    ("XIII",                   [8],                   [46]),
]
# fmt: on
lengths = [x for _, bars, _ in periods for x in bars]
bpm = [q for _, _, rates in periods for q in rates]
meters = [{4: "2/4", 5: "5/8", 6: "3/4", 7: "7/8", 8: "4/4", 10: "5/4"}[n] for n in lengths]
sections = {1 + 12 * i: name for i, (name, _, _) in enumerate(periods)}
starts = [0]
for length in lengths:
    starts.append(starts[-1] + length)
assert len(lengths) == len(bpm) == 145

# Relative pulse lengths. Longer at a leaning note, shorter on the way out.
pulses = {}


def rubato(bar, *weights):
    assert lengths[bar - 1] % len(weights) == 0
    pulses[bar] = [round(bpm[bar - 1] / weight, 4) for weight in weights]


for bar in [1, 2, 5, 6, 9, 13, 14, 17, 18, 121, 122, 125, 126, 129, 133, 134, 137, 141, 142]:
    rubato(bar, 0.98, 1.075, 1, 0.95, 0.96, 0.965, 1, 1.035)
for bar in [4, 8, 12, 16, 20, 124, 128, 132, 136, 140, 144]:
    rubato(bar, 0.88, 0.925, 1.03, 1.28)
for bar in range(61, 85):
    rubato(bar, 1.06, 0.95, 1.02 if bar % 4 else 1.23)
for bar in range(85, 107):
    rubato(bar, 0.94, 1.105, 0.965)
rubato(60, 0.82, 0.83, 0.91, 1.64)
rubato(84, 1.15, 1, 0.78)
rubato(120, 0.73, 0.78, 1.27, 1.37)
rubato(143, 0.95, 1.05, 0.96, 1.1)

# Each desk has a sounding VST instance. The middle and contrabass desks use
# the cello model with their own register, bow and EQ. H = horn, Tr = trumpet,
# Tb = trombone, S A T B = voices. Left and right are listener positions.
desks = {}
parts = {}
rides = {}


def desk(name, kind, count, gain, left, right=None, eq=(), **params):
    desks[name] = (kind, count, gain, left, right if right is not None else left, eq, params)
    parts[name] = []
    rides[name] = []


desk("concertmaster", "violin", 1, -3, -0.29, eq=[(1650, -2.6, 0.75)])
desk("solo_cello", "cello", 1, 2, 0.17, eq=[(230, 1.7, 0.85)])
desk("I", "violin", 10, -13.6, -0.92, -0.28, [(1360, -2.6, 0.68), (3350, -1.5, 0.76)])
desk("II", "violin", 9, -12, -0.39, 0.14, [(1970, -2.3, 0.7)])
desk("middle", "cello", 6, -9.7, -0.09, 0.43, [(270, -1.8, 0.86)], body_ir_mix=0.53)
desk("celli", "cello", 8, -9.8, 0.08, 0.81, [(180, 1.5, 0.8)])
desk("bass", "cello", 5, -9.4, 0.0, 0.48, [(55, 8, 0.76), (232, -3, 0.72)], body_ir_mix=0.16, vibrato_depth=3.0)
for i in range(4):
    desk(f"H{i + 1}", "horn", 2, -7, -0.73 + 0.18 * i, -0.60 + 0.18 * i, [(420, 1, 0.72)], fine_tune_ct=3)
for i in range(2):
    desk(
        f"Tr{i + 1}",
        "trumpet",
        2,
        -12.8,
        -0.06 + i * 0.29,
        0.15 + i * 0.29,
        [(2450, -3, 0.8)],
        fine_tune_ct=7.5 if i == 0 else 3,
    )
    desk(
        f"Tb{i + 1}",
        "trombone",
        2,
        -9,
        0.17 + i * 0.27,
        0.33 + i * 0.27,
        [(1580, -2.8, 0.86)],
        fine_tune_ct=3 if i == 0 else 1,
    )
desk("Tu", "tuba", 2, -8.6, -0.04, 0.20, [(85, 3.5, 0.76)])
for i, (name, vowel) in enumerate(zip("SATB", [0.68, 0.775, 0.82, 0.59])):
    desk(name, "choir", 3, -9 + i * 0.42, -0.82 + i * 0.39, -0.36 + i * 0.39, vocal_vowel=vowel)
desk("Fl1", "flute", 1, -8.5, -0.43, fine_tune_ct=5)
desk("Fl2", "flute", 1, -9.5, -0.21, fine_tune_ct=5.5)
desk("Cl1", "clarinet", 1, -3.2, -0.07, fine_tune_ct=-7.5)
desk("Cl2", "clarinet", 1, -5, 0.2, fine_tune_ct=-7.5)
desk("tenor", "sax", 1, 9.5, 0.26)
desk("clay", "ocarina", 1, -15.5, 0.05, fine_tune_ct=8.5)
desk("harp", "harp", 1, -2.7, -0.68, output_gain=-10)
desk("guitar", "nylon", 1, -5.8, 0.42, body_ir_mix=0.28)
desk("marimba", "marimba", 1, -10, 0.53)
desk("bell", "glock", 1, 1.8, -0.1, output_gain=-9)
desk("dome", "hang", 1, -3.2, 0.38)
desk("kettle", "timpani", 1, -4.5, -0.27, eq=[(93, 2, 0.87)])
desk("deep", "timpani", 1, -4, 0.04, eq=[(43, 9, 0.75), (470, -5, 0.6)], membrane_drop=3.2)


def midi(key):
    if isinstance(key, int):
        return key
    return (
        (int(key[-1]) + 1) * 12
        + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[key[0]]
        + key.count("#")
        - key.count("b")
    )


def play(staff, bar, pos, dur, key, vel, art="", swell=None):
    """Slash divides a section, plus plays a chord. Timing in eighths from the bar."""
    if isinstance(key, str) and "+" in key:
        for single in key.split("+"):
            play(staff, bar, pos, dur, single, vel, art, swell)
        return
    if isinstance(key, str):
        keys = tuple(midi(p) for p in key.split("/"))
    else:
        keys = (key,) if isinstance(key, int) else key
    if len(keys) > desks[staff][1] or not 0 <= pos < lengths[bar - 1] or dur <= 0:
        raise ValueError(f"{staff}, bar {bar}: {key} at {pos} for {dur}")
    parts[staff].append((starts[bar - 1] + pos, dur, keys, vel, art, swell))


def line(staff, bar, vel, music, shift=0):
    """Each | is a bar. ~ slur, . short, ! marcato, > accent, , breath, - rest."""
    for phrase in music.strip().split("|"):
        pos = 0
        level = vel[bar] if isinstance(vel, dict) else vel
        for word in phrase.split():
            if word[0] == "@":
                level = int(word[1:])
                continue
            token = word.rstrip("~.!>,")
            art = word[len(token) :]
            key, _, length = token.partition(":")
            dur = float(Fraction(length if length else 1))
            if key != "-":
                pitches = "/".join(key.split("+")).split("/")
                transposed = tuple(midi(p) + shift for p in pitches)
                if "+" in key:
                    for m in transposed:
                        play(staff, bar, pos, dur, m, level, art)
                else:
                    play(staff, bar, pos, dur, transposed, level, art)
            pos += dur
        if abs(pos - lengths[bar - 1]) > 0.0001:
            raise ValueError(f"{staff} bar {bar} has {pos} eighths, expected {lengths[bar - 1]}: {phrase}")
        bar += 1


def sustain(staff, bar, key, vel, dur=None, pos=0, swell=None):
    """A held pitch or divisi, with optional CC11 shape (start, crest, end)."""
    play(staff, bar, pos, dur if dur is not None else lengths[bar - 1] - pos, key, vel, "", swell)


def chord(staves, bar, keys, vel, dur=None, pos=0, art="", swell=None):
    """Voice from bottom to top. A dash omits a staff."""
    for staff, key in zip(staves.split(), keys.split(), strict=True):
        if key != "-":
            play(staff, bar, pos, dur if dur is not None else lengths[bar - 1] - pos, key, vel, art, swell)


def ride(staves, *points):
    for staff in staves.split():
        rides[staff].extend(points)


def roll(bar, pos, dur, key, start, end, rate=4):
    strokes = round(dur * rate)
    for i in range(strokes):
        weight = (i / max(1, strokes - 1)) ** 1.5
        vel = start + (end - start) * weight
        play("kettle", bar, pos + i / rate, 0.78 / rate, key, round(vel) - 5 * (i % 2))


def sweep(bar, pos, dur, keys, vel, staff="harp", length=1.6):
    tones = keys.split()
    for i, tone in enumerate(tones):
        play(staff, bar, pos + dur * i / len(tones), length, tone, vel + round(10 * i / len(tones)))


strings = "bass celli middle II I"
brass = "Tu Tb2 Tb1 H4 H3 H2 H1 Tr2 Tr1"
horns = "H4 H3 H2 H1"
choir = "B T A S"

# Keep the parallel parts and pulse tables readable across barlines.
# fmt: off
# One glockenspiel attack every twelfth bar. Let the much lower handpan and
# the harp carry its resonance back to the middle of the orchestra.
question = ["G4", "Eb5", "D5", "A4", "C5", "B4", "G4", "Bb4", "Ab4", "Eb4", "F4", "G4", "C4"]
for i, (note, vel) in enumerate(zip(question, [76, 80, 68, 74, 91, 61, 70, 77, 80, 92, 83, 96, 70], strict=True)):
    bar = 12*i + 1
    key = midi(note)
    sustain("bell", bar, key+12, vel, 4)
    sustain("dome", bar, key-12, vel-2, 4, .024)
    sustain("harp", bar, key, vel-4, 3.25, .043)


# I. A clarinet alone with the bell. Each long note leaves a new voice behind.
def ask(staff, bar, level, shift=0):
    line(staff, bar, level, """
        G4~ Eb5:3~ D5:4, | A4~ C5:3~ B4:4, |
        G4~ Bb4:3~ Ab4:2~ Eb4:2 | F4:3~ G4:5,
    """, shift)


ask("Cl1", 1, {1:78, 2:76, 3:73, 4:68})
ride("Cl1", (1, -3), (1.14, -.4), (1.36, 1.7), (1.96, .3), (2.35, 1.8), (2.94, .5), (3.4, 1.5), (4.8, -.5), (5, -4), (13, -2))
sustain("solo_cello", 1, "C3", 62, 6.92, 1, (46,104,75))
sustain("middle", 1, "G3", 57, 5.85, 2, (31,88,54))
sustain("II", 1, "Eb4", 49, 3.9, 4, (26,75,60))
line("solo_cello", 2, 68, "F#3:3~ A3~ G3:3~ B2 | C3:3 D3~ Eb3:2~ C3:2 | D3:3~ G2:4 -")
line("middle", 2, 57, "A3:4~ D4:4 | Eb4:3 D4~ C4:4 | A3:3~ B3:4 -")
line("II", 2, 54, "D4:4~ G4:4 | G4:4~ Eb4:4 | D4:6 -:2")
line("Cl2", 3, 54, "-:2 G3:2~ Ab3:4")
sustain("H3", 4, "F3", 54, 6.7, 0, (44,85,29))
play("guitar", 2, 0, 3.6, "D3", 58)
play("guitar", 2, 4, 3.4, "G2+D3", 54)
play("harp", 3, 0, 3, "C3+G3", 66)
play("harp", 3, 4, 3, "Ab2+Eb3", 62)
play("dome", 4, 3, 3.5, "G3", 56)
sweep(4, 6, 2, "G3 D4 F4 G4 B4 D5", 44, length=.87)

# A second theme (the arch) begins on the wrong side of the cadence, over Ab.
arch = "Eb4:2~ Bb4:3~ C5 D5 Eb5 | G5:3~ F5 Eb5:2~ D5 F5 | Eb5:3~ Bb4 Cb5:2~ Ab4:2 | G4:3 D5 B4:2 C5 D5"
line("concertmaster", 5, {5:76,6:82,7:74,8:71}, arch)
line("solo_cello", 5, 74, "C3:3 Eb3 G3:2 Bb3:2 | Ab3:3~ C4 Bb3:2 F3:2 | G3:4~ Gb3:2~ F3:2 | Eb3:3 F3~ G3:3 -")
line("bass", 5, 66, "Ab1:4~ G1:4 | F1:4 Bb1:4 | Eb2:4 Ab1:4 | G1:7 -")
line("middle", 5, 58, "Eb4:4~ D4:4 | C4:4~ Bb3:4 | Bb3:4~ Cb4:4 | Bb3:3~ D4 B3:3 -")
line("II", 5, 55, "G4:4~ Bb4:4 | Ab4:4~ F4:4 | Eb4:4~ Eb4:4 | G4:3 F4:4 -")
line("Fl1", 6, 62, "-:4 Bb5~ Ab5 G5~ F5 | G5:3 D5~ Eb5:3 - | -:4 G5:2 F5:2")
line("Cl1", 7, 60, "-:4 Ab4:2~ F4:2 | F4 Eb4 D4:2~ F4:2 D4 B3")
line("H1", 7, 63, "G3:4~ Ab3:4 | Bb3:3 D4:5")
for bar, arpeggio in [(5,"Ab2 Eb3 G3 C4 Eb4 Bb4"), (6,"F2 C3 Ab3 C4 G4 Ab4"),
                       (7,"Eb2 Bb2 G3 Bb3 Eb4 G4"), (8,"G2 D3 G3 Bb3 Eb4")]:
    sweep(bar, 0, 3.6, arpeggio, 55, length=2.2)
play("harp", 7, 4, 3.55, "Ab2+Cb4+Eb4", 55)
sweep(8, 5, 3, "G2 D3 F3 B3 D4 F4 G4 Ab4", 58)
# A different answer on the second turn. Borrow the leading tone from A minor.
line("I", 9, 78, "G4~ Eb5:3~ D5:4 | A4~ C5:3~ B4:4 | G#4~ B4:3~ A4:2~ E4:2 | F4:3~ G4:4 -")
line("II", 9, 66, "Eb4:2~ G4 F4~ Bb4:2 A4 G4 | F4:2~ A4 F4~ E4:3 D4 | E4:4~ C4:4 | D4:2 F4~ Bb4 F4:3 -")
line("middle", 9, 68, "C4:4~ Bb3:2 F3:2 | C4:4~ G#3:4 | B3:2 E4:2~ E4:4 | Ab3:3~ D4 F4:2 D4:2")
line("celli", 9, 71, "Eb3:3 D3~ F3:2 Bb2:2 | A2 C3 F3:2 E3:3~ G#3 | B3:2~ G#3 E3~ A3:2~ G3:2 | F3:3~ D3 Bb2:3 -")
line("bass", 9, 68, "Eb2:4 D2:4 | C2:4 B1:4 | E2:4 A1:2 G1:2 | F1:4 Bb1:4")
line("Cl1", 9, 69, "-:4 F4:2~ G4 A4 | C5:3 D5~ E5:2 B4:2 | - E4~ G#4 B4 C5:3 A4 | Bb4:3 F4 D4:2 -:2")
line("tenor", 9, 72, "G3:3 Bb3~ D4:3 - | C4:3 A3 B3:3 - | -:2 B3:2~ C4:3 -")
line("Fl2", 10, 65, "-:4 E5:3 F#5 | G#5:2~ E5 B4 C5:4 | -:4 F5~ G5 Ab5 Bb5")
sustain("H2", 9, "G3", 63, 3.8)
sustain("H1", 10, "E4", 66, 3.8, 4)
chord("H4 H3 H2 H1", 12, "Bb2 F3 Ab3 D4", 75, 4, 4, swell=(42,103,87))
line("harp", 9, 60, "Eb3+Bb3+G4:3 - D3+F4:3 - | C3+F3+A3:3 - B2+E3:3 - | E3 B3 E4 G#4 A3 C4 E4 G4")
sweep(12, 4, 4, "Bb2 F3 Ab3 D4 F4 Ab4 Bb4 D5 F5 Ab5 Bb5 D6", 56)
roll(12, 4, 4, "Bb2", 34, 79, 3)

# 13–24. The arch in the whole first section. The inner strings take the question.
line("I", 13, 89, """
    Eb5:2~ Bb5:3~ C6 D6 Eb6 | @85 G6:2~ F6 Eb6 D6:2~ C6 Bb5 |
    A5:3 G5~ F5:2 Eb5 C5 | D5:3~ Bb4 B4:2 D5 G5
""", -12)
# Carry only the top of the arch in a high, airborne doubling.
line("Fl1", 13, 75, "-:4 - C6 D6 Eb6 | G6:2 F6 Eb6 D6:2 C6 Bb5 | -:4 F5:2 Eb5 C5 | D5:3 - -:2 D5 G5")
line("Fl2", 14, 70, "Eb6:2 D6 C6 Bb5:2 Ab5 G5 | F5:3 Eb5 D5:2 C5 -")
line("II", 13, 73, "G4~ Eb5:3~ D5:4 | Ab4~ C5:3~ Bb4:4 | C5:2~ Bb4 G4 A4:2~ F4:2 | F4:3~ D4 G4:2 F4 D4")
line("middle", 13, 72, "Bb3:3 G3 C4:3 Bb3 | C4:2 D4 Eb4 F4:2 Eb4 D4 | C4:4 C4:2~ Eb4:2 | D4:4 B3:4")
line("celli", 13, 83, "Eb3:2 Bb2 Eb3 G3 Bb3 G3 F3 | Eb3:2 G3 Ab3 Bb3:3 F3 | G3:2~ Bb3:2 C4:2 A3:2 | Bb3:2~ F3 D3 G3:3 -")
line("bass", 13, 82, "Eb2:4 C2:4 | Ab1:4 Bb1:4 | G1:4 A1:4 | Bb1:4 B1:4")
line("H1", 13, 81, "G4:3 F4~ Eb4:3 - | Eb4:2~ F4 G4 F4:3 - | F4:4~ Eb4:4 | D4:3 F4 G4:3 -")
line("H2", 13, 77, "Eb4:3 D4~ C4:3 - | C4:4 D4:3 - | D4:4~ C4:4 | Bb3:4~ B3:4")
line("Cl2", 15, 72, "Bb3:2 D4 G4 F4 Eb4 C4 A3 | Bb3:2 F4 D4~ G4:2 -:2")
line("Cl1", 15, 76, "D4:2 F4 Bb4 A4 G4 Eb4 C4 | D4:2 A4 F4 B4:2 D5:2")
for bar, key in [(13,"Eb2+Bb3"), (14,"Ab2+Eb4"), (15,"G2+D4"), (16,"Bb2+F4")]:
    play("harp", bar, 0, 3.5, key, 74)
play("kettle", 13, 0, 2.3, "Eb2", 83)
play("kettle", 16, 4, 2, "G2", 74)

line("I", 17, 93, "G4~ Eb5:3~ D5:2 C5 Bb4 | A4~ C5:3~ Eb5:2 F5 Ab5 | G5:3 Eb5~ F#5:2 A5:2 | B5:3 A5 G5:3 -")
line("II", 17, 83, "Eb4:3 G4~ Bb4:2 G4:2 | F4:3 A4 Ab4:2 C5:2 | Eb5:2 D5 C5 D5:4 | F5:4 D5:3 -")
line("middle", 17, 77, "G3 C4 D4 Eb4 E4:2 C4:2 | C4 F3 A3 C4 F4:2~ Eb4:2 | C4:3 Eb4 A3:2 C4:2 | D4:3 F4 B3:3 -")
line("celli", 17, 87, "C3 G3 C4:2 Bb3:2 E3:2 | F3:2~ G3 A3 Ab3:2~ F3:2 | Eb3 C3 Eb3 G3 A3 D3 F#3 C4 | B3:3 A3 G3:3 -")
line("bass", 17, 86, "C2:4 Bb1:4 | A1:4 Ab1:4 | G1:4 F#1:4 | G1:7 -")
line("H1", 17, 91, "G3~ Eb4:3~ D4:4 | A3~ C4:3~ Eb4:4 | G4:4 F#4:3 - | G4:6 -:2")
line("H2", 17, 87, "C4:4~ Bb3:4 | A3:4~ Ab3:4 | C4:3~ Eb4 D4:3 - | B3:6 -:2")
chord("H4 H3", 17, "C3 G3", 82, 4)
chord("H4 H3", 18, "F3 C4", 79, 4, 4)
chord("Tb2 Tb1 H4 H3", 19, "D3 A3 A3 C4", 87, 3.66, 4)
chord("Tu Tb2 Tb1 H4 H3 Tr2 Tr1", 20, "G1 G2 D3 G3 D4 F4 B4", 91, 6.2, swell=(118,90,35))
line("Fl1", 17, 78, "-:4 G5 Bb5 C6 D6 | C6:3 A5~ C6:2 Ab5:2 | G5:2 Bb5 C6 D6:3 F#6 | G6:4 -:4")
sweep(17, 0, 4, "C2 G2 C3 Eb3 G3 C4 Eb4 G4 Bb4 C5 D5 Eb5", 69)
sweep(19, 4, 4, "D3 F#3 A3 C4 D4 F#4 A4 C5 D5 F#5 A5 C6", 77)
roll(19, 4, 4, "D2", 56, 95, 3)
play("kettle", 20, 0, 3, "G2", 102)
# The phrase loses a beat, then another. Keep the centre clear for the reeds.
line("Cl1", 21, 76, "G4. Eb5:2> D5. -:2 Bb4. G4. | F#4. D5:2> C5. - D4. Eb4. F#4. | G4. Eb5:2> D5. A4. C5. | B4. - -:2")
line("Fl1", 21, 72, "-:4 G5. Eb6:2> D6. | -:4 A5. F6:2> Eb6. | -:3 D6. A5. C6. | B5. - -:2")
line("II", 21, 72, "-:2 G4. Eb5:2> D5. -:2 | -:2 F#4. D5:2> C5. -:2 | D4. Bb4:2> A4. Eb4. G4. | F#4. - -:2")
line("celli", 21, 72, "C3! - G2. - Eb3! - G2. - | D3! - A2. - C3! - A2. - | Bb2! - G2. A2. C3. Eb3. | D3! - -:2")
line("bass", 21, 69, "C2:2! -:2 Eb2:2! -:2 | D2:2! -:2 F#2:2! -:2 | G2. - - A1. - - | D2! - -:2")
line("marimba", 22, 65, "D3. - - A3. - - C4. A3. | Bb3. - D4. A3. C4. Eb4. | D4. - -:2")
play("kettle", 24, 0, .7, "D2", 68)


# II. The question, compressed into two bars of seven. Imitation at the fifth,
# then a low answer under the countersubject. Play this very lightly.
subject = "D4. Bb4:3/2~ A4:1/2 E4. G4> F#4:2 | D4. F4~ Eb4. Bb3. C4 D4 G3!"
line("Cl2", 25, 82, subject)
line("Cl1", 27, 85, subject, 7)
line("celli", 29, 96, subject, -12)
line("II", 31, 95, subject, 7)
line("marimba", 25, 68, "D4. - G3. - - D3. A3. | Bb3. - - G3. A3. - D3. | A3. - D4. - - A3. E4. | F4. - - Bb3. C4. - D4.")
line("bass", 25, 70, "G2! -:2 -:2 D2! - | -:3 C2. D2. - G1! | D2! -:2 -:2 A1! - | -:3 G1. A1. - D2!")
line("Cl2", 27, 73, "- D4 F4 A4:2~ E4 C#4 | D4:2~ C4 Bb3. A3. G3. F3. | G3:2 - -:4 | -:3 G4. A4. F#4. G4.")
line("Fl1", 27, 72, "-:5 A5. E5. | F5. A5. G5. D5 Eb5 E5 F5. | - D5 G5 Bb5:2~ A5 F#5 | G5:2 F5 Eb5. D5. C5. Bb4.")
line("middle", 27, 71, "D4. - - E4. - A3. - | F3. - G3. - A3. - D3. | G3. - Bb3. G3. G3. D4. C4. | Bb3. - C4. G3. F#3. A3. D4.")
line("I", 29, 81, "-:3 Bb4~ C5 D5 A4 | Bb4. D5. Eb5. G5:2~ F#5 G5 | F5:2 E5 D5 C5 E5:2 | D5:2~ C5 Bb4. A4. G4. F4.")
line("Cl1", 29, 75, "G4! - - G4! - D4. - | G4:2~ F4 Eb4. D4. C4. Bb3. | A3. - - B3. - C#4. - | D4:2 - - E4. C#4. D4.")
line("bass", 29, 81, "G1:2! - C2. - D2! - | Bb1! - Eb2. C2. D2. - G1! | D2:2! - G1. - A1! - | F2! - Bb1. G1. A1! - D2!")
line("celli", 31, 83, "D3. - F3. E3. - A3. G3. | F3. A3. Bb3. D4. E3. A3. D3.")
line("tenor", 31, 85, "- D4:2~ B3 G3 A3 E4 | F4:2 E4 D4 C#4:2 A3")
# When three beats arrive, the last two notes ricochet between desks.
line("I", 33, 80, "Bb4. G5:2> F5. -:2 | -:2 A4. F5:2> E5. | -:4 F5. D5. A4. | E5! - C#5! - -")
line("II", 33, 77, "-:2 G4. Eb5:2> D5. | F4. D5:2> C5. -:2 | -:2 D5. Bb4:2 A4. E4. | C#5! - A4! - -")
line("Fl2", 33, 73, "-:4 Eb5. C6. | A5. F5. -:2 C5. A5. | F5> D5. - - D5. Bb5. G5. | A5! - E5! - -")
line("Cl1", 33, 79, "D4:2 G4:2 C5:2 | A4:2 F4:2 E4:2 | D4:2~ F4 G4 A4 Bb4 B4 | C#5! - - -:2")
line("marimba", 33, 78, "Bb3. F3. - G3. C4. - | F3. C4. - A3. C4. - | D4. - Bb3. - G3. - E3. | A3! - A2! - -")
line("celli", 33, 82, "Bb2! - Eb3! - C3! - | F3! - D3! - A2! - | D3:2! Bb2. - G2. - E3. | A2! - E3! - -")
line("bass", 33, 81, "Bb1! -:2 Eb2! -:2 | F2! -:2 D2! -:2 | D2! - Bb1. - G1. - E2. | A1! - A1! - -")
chord("H4 H3 H2 H1", 36, "A2 E3 A3 C#4", 76, 1, 0, "!")
chord("H4 H3 H2 H1", 36, "E3 A3 C#4 E4", 76, 1, 2, "!")

# A false miniature cadenza. The guitar's dry attacks shadow the saxophone.
line("tenor", 37, 91, "A3. F4:3/2~ E4:1/2 B3. D4> C#4:2 | A3. C4~ Bb3. F3. G3 A3 D3! | F3~ A3 D4 E4:2 C4 | Bb3:2~ A3 G3:2 -")
line("guitar", 37, 80, "D3. - A3. G3. - A2+E3. - | F3. - Bb2. G3. A2. - D3. | F2. C3. F3. - G3+C4. - | G2. D3. - C3. G3. -")
# The handpan fills in the spaces in the guitar rhythm.
line("dome", 37, 58, "-:4 D4 - A3 | - C4 - Bb3 - A3 - | - - - C4 - G3 | -:2 Bb3 -:2 C4")
line("harp", 38, 63, "-:3 Bb3 D4 E4 F4 | A4:2 F4 E4:2 C4 | D4:3 C4:2 -")
line("concertmaster", 39, 72, "A4:2~ C5 G4:2 E4 | F4:2~ D4 E4:2 -")
line("Cl1", 39, 71, "-:3 G4. C5. E5. | D5 C5 Bb4~ G4:2 -")
line("Fl1", 40, 65, "-:3 C5. E5. G5.")
# The entries begin to crowd one another. The third is upside down.
line("Fl1", 41, 77, "F5. Db6:3/2~ C6:1/2 G5. Bb5> Ab5:2 | F5. Ab5~ F5. Db5. Eb5 G5 C5!")
line("Cl2", 41, 80, "F4. - Ab4. G4. - C4. - | C4. Ab4:3/2~ G4:1/2 Db4. F4> E4:2 | C4! Eb4 Db4 Ab3. Bb3. C4.")
line("I", 41, 77, "C5. - F5. - - C5. E5. | F5. Eb5. Db5. Bb4. - G5. E5. | F5. A4:2 Bb4. F5. D5. | G5:2~ Ab5 G5. F5. Eb5.")
line("II", 41, 73, "-:3 Db5. Bb4. G4. - | Ab4. - F4. Db4. - C4. - | - C5. F5. D5. Bb4. F4. | Eb4. G4:2 C5:2 Bb4.")
line("celli", 41, 83, "F3! - Eb3. Db3! - C3! - | F3! - Db3. Bb2! - C3! - | F3! - A2. Bb2! - D3. | Eb3:2! Eb3. C3! - G2.")
line("bass", 41, 80, "F2! - - Db2! - C2! - | Ab1! - - Bb1! - C2! - | F2! - - Bb1! - - | Eb2! - - C2! - -")
line("marimba", 41, 74, "F4. - C4. Db4. - C4. G3. | Ab3. - F4. Bb3. Db4. C4. - | F4. C4. - Bb3. F4. - | Eb4. G4. - C4. G3. -")
line("H1", 43, 76, "F4:2~ Eb4 D4:2 F4 | G4:2~ Ab4 G4:2 -")
line("H2", 43, 72, "C4:2 A3 Bb3:2 D4 | Eb4:2 F4 Eb4:2 -")
# A wedge closes onto G. A pair of clipped bars of five throws us forward.
line("I", 45, 93, "G4. Eb5:3/2~ D5:1/2 A4. C5> B4:2 | G4. Bb4~ Ab4. Eb4. F4 G4 C4! | Db5! - C5! B4. - | D5! - G5. F5. D5.")
line("II", 45, 83, "Eb4 G4 C5 F4. - D4. - | Eb4. D4. C4. Ab4. Ab4 G4 Eb4! | F4! - Eb4! D4. - | B4! - D5. B4. Ab4.")
line("middle", 45, 81, "C4:2~ Bb3 A3. F3. G3:2 | G3. Bb3. C4. C4. D4. B3. C4! | Ab3! - G3! F3. - | G3! - F3. G3. B3.")
line("celli", 45, 86, "C3. - Eb3. D3. A2. G2. D3. | C3. G2. Ab2. Eb3. F3. D3. C3. | Db3! - C3! B2. - | G2! - D3. F3. G3.")
line("bass", 45, 88, "C2:2! - D2. - G1! - | C2:2! Ab1. - F1. G1. C2. | Db2! - C2! B1. - | G1! - G2. F2. D2.")
line("Fl1", 45, 76, "-:3 A5. C6> B5:2 | G5. Bb5~ Ab5. Eb5. F5 G5 C5! | F5! - Eb5! D5. - | G5! - B5. G5. F5.")
line("Cl1", 45, 78, "-:3 F4. A4> G4:2 | Eb4! G4~ F4. C4. D4 D4 Eb4! | Ab4! - G4! F4! - | D4! - G4. D4. B3.")
line("Tr1", 47, 86, "Db5! - C5! B4. - | D5! - -:3")
line("Tr2", 47, 82, "Ab4! - G4! F4. - | B4! - -:3")
for bar, at, chord_tones in [(47,0,"Db3 Ab3 Db4 F4"),(47,2,"C3 G3 C4 Eb4"),
                             (47,3,"B2 F3 B3 D4"),(48,0,"G2 G3 B3 D4")]:
    chord(horns, bar, chord_tones, 86, .86, at, "!")
roll(48, 1, 4, "G2", 59, 99, 3)

# 49–60. The floor drops. The low orchestra takes the accented rhythm while
# the firsts race up through it. The harmonic pivots are in the bass line.
forge = [
    # two four-eighth spans, each low-to-high
    ("C2 G2 C3 Eb3 G3 C4", "A1 F2 C3 F3 A3 C4"),
    ("Bb1 G2 C3 Eb3 G3 C4", "Ab1 Eb2 C3 Eb3 Ab3 C4"),
    ("F1 Db2 Ab2 Db3 F3 Ab3", "G1 Eb2 Bb2 Eb3 G3 Bb3"),
    ("Cb2 Ab2 Cb3 Eb3 Ab3 Cb4", "Bb1 F2 Bb2 D3 F3 Ab3"),
    ("Eb2 Bb2 Eb3 Gb3 Bb3 Eb4", "Db2 Gb2 Bb2 Db3 Gb3 Bb3"),
    ("Cb2 Gb2 Cb3 Eb3 Gb3 Bb3", "Ab1 Eb2 Cb3 Eb3 F3 Ab3"),
    ("F#1 C#2 A2 C#3 F#3 A3", "A1 E2 C#3 E3 A3 C#4"),
    ("G1 D2 B2 D3 G3 B3", "B1 F#2 B2 D#3 F#3 A3"),
    ("E2 B2 E3 G3 B3 E4", "D2 B2 E3 G3 B3 D4"),
    ("C2 G2 C3 E3 A3 C4", "A#1 F#2 C#3 F#3 A#3 C#4"),
]
for bar, spans in enumerate(forge, 49):
    for half, voicing in enumerate(spans):
        bass, fifth, low, third, upper, top = map(midi, voicing.split())
        t = 4*half
        level = 92+(bar-49) + (4 if half==0 else -2)
        sustain("bass", bar, bass, level, 3.78, t)
        # Keep the low octave clear between downstrokes.
        if not half or bar in (51,54,56,58):
            play("Tu", bar, t, 3.85 if bar%2 else 2.2, bass, level-2, "!" if bar%2==0 else "")
        if bar%2 or half:
            chord("Tb2 Tb1", bar, f"{voicing.split()[2]} {voicing.split()[4]}", level-3, 2.85, t, "!")
        # A specific bow pattern for each half of a phrase, broken by rests.
        lower = [low, upper, third, upper, low, upper, top, upper]
        if (bar+half)%2:
            lower = [low, third, upper, top, upper, third, low, fifth+12]
        for j, key in enumerate(lower):
            if bar in (50, 54, 57) and j in (1, 2, 6):
                continue
            play("celli", bar, t+j*.5, .47, key, level-12+(14 if j in (0, 3, 6) else 0), ">" if j==0 else "")
        for j, key in enumerate((third+12, upper+12, top+12, upper+12)):
            play("II", bar, t+.5+j, .46, key, level-8 if j%2 else level-2)
        if bar in (49, 51, 53, 56, 57) and half == 0:
            play("deep", bar, t, 2.3, bass, 105)
        if not half or bar in (51, 53, 55, 58):
            play("kettle", bar, t, .97, bass+12, level+2)
        if bar in (49, 53, 55, 57) and not half:
            play("harp", bar, 0, 2.44, bass, 95)
            sweep(bar, .04, 1, " ".join(voicing.split()[2:]), 77)
# The arch in the low horns, the six-note question in the upper pair.
line("H1", 49, 102, "G3~ Eb4:3~ D4:4 | G3~ C4:3~ C4:3 - | Ab3 Db4:3 Eb4:3 G4 | Ab4:2~ Gb4 Eb4 D4:3 -")
line("H2", 49, 98, "Eb3~ C4:3~ A3:4 | Eb3~ G3:3 Ab3:3 - | F3~ Ab3:3 Bb3:3 Eb4 | Eb4:2 Cb4:2 Bb3:3 -")
line("H3", 49, 97, "Eb3:2~ Bb3:2 A3 C4 D4 F4 | G4:3~ F4 Eb4:2 C4 Ab3 | F3:3 Db3 G3:2 Bb3:2 | Cb4:3 Ab3~ F3:3 -")
line("H4", 49, 93, "C3:4~ F3:4 | C3:4 Eb3:3 - | Db3:4 Eb3:4 | Ab3:2 Eb3:2 F3:3 -")
line("I", 49, 95, """
    G4> C5 Eb5 G5 A5:2~ G5 F5 | Eb5:3 F5 G5:2 Eb5 C5 |
    Ab4~ Db5 F5 Ab5 Bb5:2~ G5 Eb5 | Gb5:3 Eb5 D5 F5 Ab5 Bb5
""")
line("middle", 49, 84, "C4:3 G3 F3:2 A3 C4 | Eb4:2 D4 C4 Ab3:2 C4:2 | Db4:3 Ab3 G3:2~ Bb3:2 | Ab3:3 Eb3 F3 Bb3 D4 F4")
line("Tr1", 50, 91, "-:4 Eb5! - C5. Ab4. | F4:3! - G4:3! - | Ab4:3! - Bb4! - D5:2!")
line("Tr2", 50, 88, "-:4 C5! - Ab4. Eb4. | Db4:3! - Eb4:3! - | Eb4:3! - F4! - Bb4:2!")
line("Fl1", 51, 79, "Ab5~ Db6 F6 Ab6 G6:2~ Eb6 Bb5 | Cb6:3 Ab5 Bb5 D6 F6 Bb6")
line("Cl1", 51, 82, "F4 Ab4 Db5 F5 Eb5:2 Bb4 G4 | Ab4:3 Cb5 Bb4 Ab4 F4 D4")
line("I", 53, 102, "Bb4~ Gb5:3~ F5:3 Db5 | Eb5~ Gb5:3~ F5:2 Eb5 Cb5 | C#5:2 F#5 A5 C#6:2 B5 A5 | G5:3 D5 D#5:2~ F#5 A5")
line("I", 57, 107, "B5:2 G5 E5 B5:2 G5 E5 | A5:2 E5 C5 A#5:2 F#5 E5 | D#5 F#5 B5 C6:2~ B5 | B5! - B5! B5! -:4")
line("middle", 53, 91, "Gb3:3 Bb3 Db4:2 Bb3:2 | Gb3:2 Cb4 Eb4 Cb4:2 Ab3:2 | A3:2 F#3 A3 C#4:2 E4:2 | D4:3 B3 F#3:2 A3:2")
line("middle", 57, 95, "G3:2 B3 E4 G3:2 B3 D4 | E4:2 C4 A3 F#3:2 A#3 C#4 | B3:2 D#4 F#4:2 A3 | D#4! - D#4! D#4! -:4")
line("Tr1", 53, 98, "Bb4~ Gb5:3~ F5:3 Db5 | Eb5~ Gb5:3~ F5:2 Eb5 Cb5 | C#5:2! -:2 E5:2! -:2 | D5:3 D5 D#5:2 F#5 A5")
line("Tr2", 53, 94, "Gb4~ Eb5:3~ Db5:3 Bb4 | Cb5~ Eb5:3~ Cb5:2 Ab4:2 | A4:2! -:2 C#5:2! -:2 | B4:3 G4 B4:2 D#5 F#5")
line("Tr1", 57, 105, "G5:3! - G5:3! - | E5:3! - F#5:3! - | F#5:3~ A5:2~ F#5 | F#5! - F#5! F#5! -:4")
line("Tr2", 57, 99, "E5:3! - D5:3! - | C5:3! - C#5:3! - | D#5:3~ F#5:2~ D#5 | D#5! - D#5! D#5! -:4")
for bar, first, second in [(53,"Eb3 Gb3 Bb3 Eb4","Db3 Gb3 Bb3 Db4"),(54,"Cb3 Gb3 Cb4 Eb4","Ab2 Eb3 Cb4 F4"),
                          (55,"F#3 A3 C#4 F#4","A2 E3 A3 C#4"),(56,"G2 D3 B3 D4","B2 F#3 A3 D#4"),
                          (57,"E3 G3 B3 E4","B2 G3 B3 E4"),(58,"C3 E3 A3 C4","C#3 F#3 A#3 E4")]:
    chord(horns, bar, first, 99, 3.7)
    chord(horns, bar, second, 102, 3.7, 4)
line("Fl2", 57, 83, "E6:2 B5 G5 E6:2 B5 G5 | E6:2 C6 A5 F#6:2 C#6 A#5 | B5 D#6 F#6 A6:2 F#6 | D#6! - F#6! B5! -:4")
line("Cl2", 57, 85, "E4:2 G4 B4 E4:2 G4 B4 | E4:2 A4 C5 F#4:2 A#4 C#5 | B4:2 A4 F#4 D#4:2 | B3! - F#4! B4! -:4")
line("II", 59, 104, "F#5:2 D#5 A5:2 F#5 | F#5! - F#5! F#5! -:4")
line("celli", 59, 104, "B2 D#3 F#3 A3 C4 A3 | F#3! - F#3! F#3! -:4")
line("bass", 59, 104, "B1! B2. F#2. B1! B2. F#2. | B1! - B1! B1! -:4")
roll(59, 0, 6, "B2", 71, 108)
chord("Tu Tb2 Tb1 " + horns, 59, "B1 B2 F#3 B2 F#3 A3 D#4", 103, 5.86, swell=(86,114,124))
for pos in (0, 2, 3):
    chord("Tu Tb2 Tb1 " + horns, 60, "B1 B2 F#3 B2 F#3 A3 D#4", 114, .9, pos, "!")
    play("kettle", 60, pos, .69, "B2", 113)
play("deep", 60, 3, 1.8, "B1", 114)


# III. A single B survives the cut. In the silence the saxophone starts to
# sing. Its last three notes are the beginning of the cello's answer.
sustain("solo_cello", 61, "E2", 53, 3.9, 2, (33,91,67))
line("tenor", 61, 77, """
    -:4 B3:2~ | @86 G4:3~ F#4 E4 D4 | C#4~ D4 E4 A4:3~ |
    @77 G4:2~ F#4 B3:2, - | @87 E4:2~ B4:3 A4 | F#4:2 E4 D#4~ F#4 A4 |
    @82 G4:4, - F#4 | @73 E4:2~ D4 B3:2, -
""")
ride("tenor", (25, 0), (31, -3), (37, -5), (40, -5), (61, -.5), (64, .75), (65.5, 0), (66.7, 1.8), (68.8, -.5), (72, 0))
line("solo_cello", 62, 65, "D3:4~ B2:2 | C#3:3 A2:2~ E3 | C3:4 G2:2")
line("solo_cello", 65, 75, "A2~ E3 C4:3~ B3 | A3:2~ G3 F#3:3~ | B3:3 E3:2 F#3 | G3:2~ A3 B3:2 D4")
line("guitar", 62, 63, "D3+G3:3 - B3:2 | A2+E3:3 - E4:2 | C3+G3:3 - E4 B3")
line("guitar", 65, 60, "A2 E3 B3 C4:3 | B2 F#3 A3 D#4:3 | E2+B2+G3:4 -:2")
# A shadow of the saxophone lies above it, fading in after each attack.
sustain("concertmaster", 62, "B4", 52, 5.85, 0, (25,70,21))
sustain("concertmaster", 63, "A4", 48, 5.9, 0, (26,64,23))
sustain("concertmaster", 64, "G4", 52, 5.8, 0, (24,66,35))
sustain("Fl2", 64, "E5", 48, 3.8, 2, (25,71,24))
sustain("II", 65, "A4/E5", 57, 5.8, 0, (33,85,66))
sustain("II", 66, "B4/D#5", 58, 5.9, 0, (48,92,68))
sustain("II", 67, "B4/E5", 56, 5.90, 0, (50,81,56))
line("middle", 65, 53, "E4:6 | D#4:6 | E4:6 | B3:3 D4:3")
line("bass", 65, 56, "A1:6 | B1:6 | E2:6 | D2:5 -")
line("Cl2", 66, 57, "-:3 F#4:3~ | E4:4 B3:2 | D4:3~ F#4:2 -")
sweep(67, 0, 3, "E3 B3 G4 B4 F#5", 48, length=2.9)
play("harp", 68, 0, 4.5, "D3+A3", 61)
# The arch, now in the tenor register, with the orchestral colours entering late.
line("solo_cello", 69, 89, "E3:2~ B3:2 C4 D4 | E4:2~ D4 C4 B3 A3 | G3:2~ E4:2~ D4 C4 | B3:2~ A3 F#3:2, -")
ride("solo_cello", (1, -3), (4.8, -3), (5, -2), (8.9, -1), (61, 0), (64, -.6), (65.5, -2.6), (66.6, -2.8), (67, -1.5),
     (69, -1.6), (71.4, -1.7), (72.15, -3), (72.9, -6), (73, -2), (85, 0))
line("bass", 69, 65, "C2:6 | A1:6 | G1:2~ F#1:4 | B1:5 -")
line("celli", 69, 60, "G2:4 E3:2 | F#3:2~ E3 C3:2 A2 | A2:2~ C3:2~ E3:2 | D#3:5 -")
line("middle", 69, 65, "E4:3 D4 C4 B3 | C4:4~ F#3:2 | A3:4 C4:2 | B3:4 -:2")
line("II", 69, 66, "G4:2~ B4:4 | A4:3~ G4 E4:2 | C5:3~ B4 A4:2 | F#4:5 -")
line("I", 69, 69, "-:2 G5:3 F#5 | E5:2~ B5:3 A5 | G5:2~ A5:2 F#5 E5 | D#5:4 -:2")
line("Cl1", 69, 67, "-:4 B4:2 | A4:2~ E5 D5 C5:2 | E5:4, D5 C5 | B4:5 -")
line("H1", 69, 64, "G3:6 | A3:5 - | A3:3~ C4:3 | B3:5 -")
line("H2", 69, 62, "E3:6 | C3:5 - | C3:3~ E3:3 | D#3:5 -")
sustain("clay", 71, "E5", 50, 3.85, 0, (22,77,19))
sweep(70, 0, 4, "A2 E3 F#3 C4 E4 A4 B4 C5", 52)
play("harp", 71, 2, 3.6, "F#2+C3+A3", 69)
play("dome", 72, 0, 3.1, "B2", 61)

# Four moving choral lines. A descending chromatic bass, a rising soprano,
# then a second, nearly unaccompanied cadence. Individual vowels stay open.
line("S", 73, 71, "E4:3~ G4:2~ A4 | B4:4~ A4:2 | C5:3~ D5 C5:2 | A4:3~ Ab4:2, -")
line("A", 73, 65, "C4:4 D4:2 | D4:3~ E4 F#4:2 | F4:4~ E4:2 | F4:3~ Eb4:2, -")
line("T", 73, 69, "G3:3~ B3:3 | A3:4~ B3:2 | A3:3~ Bb3 G3:2 | C4:3~ C4:2, -")
line("B", 73, 73, "C3:6 | B2:6 | Bb2:6 | A2:3~ Ab2:2, -")
for i, voices in enumerate([("Ab2 Db4 F4 Ab4", "Ab2 C4 F4 Bb4"),
                            ("G2 Bb3 Eb4 Bb4", "G2 Db4 F4 C5"),
                            ("Ab2 C4 Eb4 C5", "C3 C4 G4 Eb5"),
                            ("A2 C4 Eb4 A4", "D3 C4 F#4 A4")]):
    level = [72,76,83,74][i]
    chord(choir, 77+i, voices[0], level, 3, 0, "~")
    chord(choir, 77+i, voices[1], level+2, 3, 3)
ride(choir, (49, 0), (72.8, -4), (73.65, 1), (74.7, 3.5), (75.7, 4), (76.9, -.5),
     (78, 3), (79.6, 5), (80.9, -.5), (81, 0))
sustain("Fl1", 75, "E5", 52, 5.84, 0, (25,85,40))
sustain("clay", 75, "C5", 54, 4.85, 1, (28,78,27))
sustain("concertmaster", 76, "C5", 49, 5.87, 0, (25,69,33))
line("celli", 77, 67, "Db3:4 Ab2:2 | Eb3:4 G3:2 | Ab3:3~ G3 Eb3 C3 | A2:3 D3:2 -")
line("middle", 77, 64, "F3:4 Bb3:2 | Bb3:3 Db4:3 | C4:2~ Bb3 Ab3 G3:2 | Eb4:3 D4:3")
line("II", 77, 65, "Ab4:2 F4:2 Ab3:2 | Eb4:2~ G4:2 Bb4:2 | Ab4:3~ G4 C5:2 | C5:3~ A4:2 -")
line("I", 77, 74, "F5:3~ Eb5 Db5 C5 | Bb4:2~ F5:3 Eb5 | C5:2~ G5:2 Ab5 Bb5 | A5:3 F#5:2 -")
line("H1", 78, 65, "-:3 Bb3:3~ | C4:3 Eb4:3 | Eb4:3 D4:3")
line("H2", 78, 63, "-:3 G3:3~ | Ab3:3 G3:3 | A3:3 F#3:3")
sweep(77, 0, 3, "Db3 Ab3 Db4 F4 Ab4 C5", 57)
sweep(79, 0, 4.5, "Ab2 Eb3 Ab3 C4 Eb4 G4 Ab4 C5 Eb5 G5", 72)
play("harp", 80, 3, 2.45, "D3+A3+C4+F#4", 62)
# The choir holds the open fifth. The guitar plays three quietly displaced
# waltz beats before the orchestra has learned the new time.
chord(choir, 81, "G2 G3 D4 G4", 66, 5.82, swell=(88,90,56))
chord(choir, 82, "F2 F3 C4 F4", 61, 5.8, swell=(60,84,38))
chord(choir, 83, "Bb2 F3 Bb3 Eb4", 55, 3.9, swell=(42,83,22))
line("solo_cello", 81, 70, "G2:3~ Bb2:2 D3 | F3:3~ A3:2 C4 | Bb3:2~ F3 Eb3:2 D3 | D3:3 -:3")
line("guitar", 81, 64, "-:2 G3+Bb3:2 D4:2 | F2:2 A3+C4:2 F4:2 | Bb2:2 Eb4:2 D4:2 | Bb2. - F3+D4. - -:2")
line("Cl1", 81, 64, "-:3 D4~ Bb4:2 | A4:2~ F4 C4:2 - | F4:3 Eb4 D4:2 | -:4 F4. Ab4.")
line("Fl1", 83, 61, "-:4 Bb5:2 | Ab5:2~ F5 D5. -:2")
# The ocarina passes the pickup to the flute.
line("clay", 82, 56, "-:3 C5:2~ F5 | G5:2~ F5 D5, -:2")
line("harp", 84, 53, "Bb2+F3:2 - D5. F5. Ab5.")


# IV. Waltz. The second beat steals a little time from the first. The opening
# minor sixth mocks a ballroom flourish, first in the dark and then in bright light.
line("Cl1", 85, 82, """
    Bb4. Gb5:2~ F5:3 | C5. Eb5:2~ D5:2 F5 |
    Bb4. Db5:2~ Cb5:2 Gb4 | Ab4:2~ Bb4:2 -:2
""")
line("Fl1", 85, 75, "-:4 Bb5. Ab5. | A5. C6. Eb6. D6:2 F6. | Gb5. Bb5. Db6. Cb6:2 Gb5. | F5:2 D5:2 - F5.")
line("concertmaster", 86, 73, "-:3 F5 Gb5 F5 | Eb5:2~ Db5 Cb5:2 Bb4 | Ab4~ F4 D4 Bb3. -:2")
line("Cl2", 85, 64, "-:2 Eb4. Bb3. Gb3. - | -:2 A3. - Bb3. - | -:2 Gb3. - Eb4. - | F4:2~ D4:2 -:2")
# A left hand shared between the harp, guitar, and two distant string desks.
waltz = [
    ("Eb2","Gb3 Bb3 Eb4"), ("F2","A3 C4 Eb4"), ("Gb2","Bb3 Db4 Gb4"), ("Bb1","Ab3 D4 F4"),
    ("Eb2","G3 Bb3 Eb4"), ("C2","Ab3 C4 Eb4"), ("F2","Ab3 C4 F4"), ("Bb1","Ab3 D4 F4"),
    ("C2","G3 C4 Eb4"), ("B1","G3 B3 F4"), ("Bb1","G3 Bb3 E4"), ("Eb2","G3 Db4 F4"),
]
for bar, (bass_note, triad) in enumerate(waltz, 85):
    a,b,c = triad.split()
    power = 61 + (bar-85)*2
    play("bass", bar, 0, 1.75, bass_note, power+5, "!")
    if bar != 88:
        play("harp", bar, 0, 1.86, bass_note, power)
    for t in (2,4):
        if bar in (88,92,96) and t==4:
            continue
        if bar<89:
            play("guitar", bar, t, 1.3, f"{a}+{b}+{c}", power+(6 if t==2 else -3), ".")
        else:
            chord("celli middle II", bar, triad, power+(5 if t==2 else -5), 1.22, t, ".")
        if t==2 and bar%2:
            play("marimba", bar, t, 1, b, power-8, ".")
line("clay", 88, 59, "-:4 D5. F5.")
line("clay", 92, 63, "-:4 G5. F5.")
play("harp", 86, 3, 2.5, "Bb2+F4", 62)
play("harp", 87, 3, 2.5, "Cb3+Eb4", 63)
line("solo_cello", 85, 72, "Eb3:2~ Bb3 Gb3 Bb3 Eb3 | F3:3 D3:2 F3 | Gb3:2~ Bb3 Eb3:2 Cb3 | Bb2. - Bb3. - -:2")
line("I", 89, 85, """
    Eb4~ Bb4:3 C5 D5 | Eb5:2~ G5:2 F5 Eb5 | C5:3~ Ab4 Bb4 C5 |
    D5:2~ Bb4:2 G4 F4 | G4~ Eb5:2~ D5:2 C5 |
    B4~ F5:2~ E5:2 D5 | C5:3 G4 E4 G4 | Bb4. Db5:2~ C5. -:2
""")
line("H1", 89, 76, "Eb3~ Bb3:3 C4 D4 | Eb4:2~ G4:2 F4 Eb4 | C4:3 Ab3 Bb3 C4 | D4:2 Bb3:2 -:2")
line("H2", 89, 72, "-:2 G3:4 | Ab3:2 C4:3 - | Ab3:2 F3:2 Ab3:2 | F3:4 -:2")
line("Fl1", 89, 72, "-:2 G5 Bb5 D6 C6 | Bb5 Ab5 G5 C6:2 Bb5 | Ab5:2 G5 F5 G5 Ab5 | F5:2 D5:2 -:2")
line("tenor", 91, 82, "-:2 C4 Ab3 F3 Eb3 | Bb3:2~ Ab3 F3:2 - | Eb3:2 G3~ C4 C4 Eb4 | D4:3 G3 B3 D4 | E4:2~ D4 C4:2 Bb3 | G3:3 -:3")
line("Cl2", 93, 73, "Eb4:2~ C5 Bb4 G4 Eb4 | D4:2~ B4 A4 F4 D4 | G4:2~ E4 C4:2 Bb3 | Db4:2 Bb3:2 -:2")
line("Fl2", 93, 76, "G5. Eb6:2~ D6:2 C6 | B5. F6:2~ E6:2 D6 | C6:3 G5 E5 G5 | Bb5. Db6:2~ C6. -:2")
line("harp", 96, 65, "-:4 Eb4. G4.")

# The tune swings from Ab to Db, then slips sideways through two semitones.
line("I", 97, 90, """
    Ab4. F5:2~ Eb5:3 | Bb4. Db5:2~ C5:2 Eb5 | F5:3~ Ab5 Gb5 F5 |
    Eb5:2~ Db5:2 Cb5 Bb4 | A4. F#5:2~ E5:2 G5 |
    F5. Db6:2~ C6:2 Bb5 | Gb5:2 Eb5 Gb5 Bb5 Ab5 | F5:3~ Eb5 Db5 Cb5
""")
line("II", 97, 77, "C4:2~ Eb4 F4 G4 Ab4 | Bb4:2~ Ab4 G4 Ab4 C5 | Db5:2 C5 Db5 Eb5 Db5 | Cb5:2 Ab4 F4:2 Db4")
line("II", 101, 83, "E4:2~ A4 B4 C#5 E5 | Db5:2 F5 Eb5 C5 Bb4 | Eb5:2 Cb5 Bb4 Gb4 Eb4 | Db4:3 F4 Ab4 Db5")
line("H1", 97, 85, "Ab3. F4:2~ Eb4:3 | Bb3. Db4:2~ C4:3 | Db4:3 F4 Eb4 Db4 | Cb4:2 Ab3:2 -:2")
line("H2", 97, 80, "C4:2~ Db4:2 C4:2 | G3:3 Ab3:3 | Ab3:4 Bb3:2 | Gb3:2 F3:2 -:2")
line("Tr1", 101, 80, "A3. F#4:2 E4:2 G4 | F4. Db5:2 C5:2 Bb4 | Gb4:2 Eb4 Gb4 Bb4 Ab4 | F4:3 Eb4 Db4 Cb4")
line("Fl1", 99, 73, "Ab5 Bb5 C6 Db6:2 Eb6 | Gb6:2 F6 Eb6 Db6 Bb5 | C#6 E6 F#6 E6 C#6 A5 | Bb5 F6 Eb6 Db6 C6 Bb5")
line("Cl1", 101, 79, "C#5 E5 F#5 E5 C#5 A4 | Bb4 F5 Eb5 Db5 C5 Bb4 | Gb4 Bb4 Cb5 Eb5:2 F5 | Ab5:2 F5 Eb5 Db5 Cb5")
for bar, (root, inside, outside) in enumerate([
    ("Ab1","Ab3 C4","C3 Eb3"), ("Eb2","G3 Bb3","C3 Ab3"),
    ("Db2","F3 Ab3","Gb3 Bb3"), ("Gb1","Ab3 Cb4","F3 Ab3"),
    ("A1","G3 C#4","C#3 E3"), ("Bb1","F3 Bb3","Db3 F3"),
    ("Cb2","Gb3 Cb4","Eb3 Gb3"), ("Db2","F3 Cb4","Ab3 Cb4"),
], 97):
    play("bass", bar, 0, 2.5, root, 91, "!")
    chord("celli middle", bar, inside, 87, 1.5, 2, "!")
    chord("celli middle", bar, outside, 78, 1.2, 4, ".")
    if bar%2:
        play("kettle", bar, 0, 1.1, midi(root)+12, 72)
    else:
        sweep(bar, .2, 2.6, root+" "+inside, 76)
# Two bars of waltz collapse into three beats of two. The second pair
# is abruptly shorn of its last quaver.
line("I", 105, 94, "Bb4 Gb5 F5 Bb5 Gb5 F5 | C6 Ab5 F5 D5 Bb4 Ab4 | G4 Eb5 D5 B4 G4 | F4 D5 C5 Ab4 F4")
line("II", 105, 90, "Gb4 Eb5 D5 Bb5 Eb5 D5 | Ab5 F5 D5 Bb4 Ab4 F4 | Eb4 C5 B4 G4 Eb4 | D4 Bb4 Ab4 F4 D4")
line("middle", 105, 86, "Eb4! - D4! - Eb4! - | F4! - Ab3! - D4! - | C4! - D4 G3! - | Bb3! - C4 F3! -")
line("celli", 105, 90, "Eb3 Bb3 D3 Bb3 Cb3 Gb3 | Ab2 Eb3 F3 C4 Bb2 F3 | C3 G3 D3 G2 D3 | Bb2 F3 C3 F2 C3")
line("bass", 105, 90, "Eb2! - D2! - Cb2! - | Ab1! - F1! - Bb1! - | C2! - D2 G1! - | Bb1! - C2 F1! -")
line("H1", 105, 90, "Gb4:2 F4:2 Eb4:2 | F4:2 D4:2 Bb3:2 | Eb4! - D4 B3! - | D4! - C4 Ab3! -")
line("H2", 105, 89, "Eb4:2 D4:2 Cb4:2 | C4:2 Ab3:2 F3:2 | C4! - B3 G3! - | Bb3! - Ab3 F3! -")
line("Fl2", 105, 82, "-:2 D6. Bb5. Gb5. F5. | C6 Ab5 F5 D5 Bb4 Ab4 | G5 Eb6 D6 B5 G5 | F5 D6 C6 Ab5 F5")
line("marimba", 105, 79, "Eb4. - D4. - Cb4. - | Ab3. - F3. - Bb3. - | C4! - D4 G3! - | Bb3! - C4 F3! -")
roll(108, 0, 5, "F2", 51, 101, 3)


# V. The dance tips over. Five beats against the memory of three. A giant
# version of the waltz in the firsts, answered a bar later in the trumpets.
line("I", 109, 105, """
    G4! Eb5:3~ D5:2 C5:2 Ab5 G5 | A4! C5:3~ B4:2 D5:2 G5 F5 |
    Ab5:3~ G5 F5 Eb5 Db5 C5 | G5:2 Eb5 C5 A5:3~ G5 |
    F5! Db6:3~ C6:2 Bb5:2 Gb5 F5 | G5! Bb5:3~ A5:2 C6:2 F6 Eb6 |
    Db6:3~ C6 Bb5 Ab5 Gb5 F5 | E5:2 C5 A4 Eb5:3~ D5
""")
line("II", 109, 95, """
    Eb4. G4 C5 Eb5 G5 Eb5 C5. Eb5. C5. Bb4. | F#4. A4 D5 C5 A4 F#4 G4. B4. D5. B4. |
    F5:2 Eb5 Db5 C5 Bb4 Ab4 F4 | Eb5:2 C5 G4 F5:2 Eb5 C5 |
    Db5. F5 Bb5 Db6 Bb5 F5 Db5. Bb4. Db5. Bb4. | Eb5. G5 Bb5 Eb6 C6 G5 F5. A5. C6. A5. |
    Bb5:2 Ab5 Gb5 F5 Eb5 Db5 Bb4 | A4:2 G4 E4 Ab4:2 F4 D4
""")
line("H1", 109, 103, "Eb3:2~ Bb3:3 C4 D4 Eb4 G4 Ab4 | F#4:3 E4 D4:2 B3:3 - | C4:2~ F4:3 Eb4 Db4 C4 | Eb4:2 C4:2 F4:3 -")
line("H2", 109, 100, "C3:2 G3:3 Ab3 C4:2 Eb4 C4 | D4:3 C4 A3:2 G3:3 - | Ab3:2~ Db4:3 C4 Bb3 Ab3 | G3:2 Eb3:2 C4:3 -")
line("Tr1", 110, 97, "A4! C5:3~ B4:2 D5:2 G5 F5 | Ab5:3 G5 F5 Eb5 Db5 C5 | G5:2 Eb5 C5 A5:3 -")
line("Tr2", 110, 93, "F#4! A4:3~ F#4:2 B4:2 D5 B4 | F5:3 Eb5 Db5 C5 Bb4 Ab4 | Eb5:2 C5 G4 F5:3 -")
line("Tr1", 113, 104, "F4! Db5:3~ C5:2 Bb4:2 Gb4 F4 | G4! Bb4:3~ A4:2 C5:2 F5 Eb5 | Db5:3 C5 Bb4 Ab4 Gb4 F4 | E5:2 C5 A4 Eb5:3 D5")
line("Tr2", 113, 98, "Db4! Bb4:3~ Ab4:2 Gb4:2 Db4 Bb3 | Eb4! G4:3~ F4:2 A4:2 C5 A4 | Bb4:3 Ab4 Gb4 F4 Eb4 Db4 | C5:2 A4 E4 C5:3 Ab4")
line("Fl1", 109, 80, "-:6 C6 Eb6 Ab6 G6 | F#6:3 E6 D6:2 B5 G5 D5 B4 | C6:2 Ab5 G5 F5 Eb5 Db5 C5 | G6:2 Eb6 C6 A6:3 G6")
line("Fl2", 113, 83, "-:6 Bb5 Db6 Gb6 F6 | Eb6:3 Db6 C6:2 A5 F5 C5 A4 | Db6:3 C6 Bb5 Ab5 Gb5 F5 | E6:2 C6 A5 Eb6:3 D6")
# The low instruments stamp on different sides of each beat. Keep each chord
# until the next written attack. The choir enters at the second, higher wave.
weight = [
    (109,0,"C2 C3 G3 C4 Eb4 G4"), (109,6,"Ab1 Eb3 Ab3 C4 Eb4 Ab4"),
    (110,0,"F#1 D3 A3 C4 D4 F#4"), (110,6,"G1 D3 G3 B3 D4 G4"),
    (111,0,"Db2 Db3 Ab3 Ab3 Db4 F4"), (111,4,"F1 F3 Ab3 C4 F4 Ab4"),
    (112,0,"Eb2 C3 G3 C4 Eb4 G4"), (112,4,"F1 C3 A3 C4 Eb4 F4"),
    (113,0,"Bb1 Bb2 F3 Bb3 Db4 F4"), (113,6,"Gb1 Db3 Gb3 Bb3 Db4 Gb4"),
    (114,0,"Eb2 Bb2 G3 Bb3 Eb4 G4"), (114,6,"F1 C3 F3 A3 C4 F4"),
    (115,0,"Gb1 Db3 Gb3 Bb3 Db4 Gb4"), (115,4,"Db2 Db3 Ab3 Bb3 Db4 F4"),
    (116,0,"A1 E3 A3 C4 E4 A4"), (116,4,"Ab1 Eb3 Ab3 C4 Eb4 Ab4"),
]
for bar, at, pitches in weight:
    root, low, high, mid, fourth, top = pitches.split()
    dur = lengths[bar-1]-at if at else lengths[bar-1]-4
    power = 102 if not at else 94
    chord("bass Tu Tb2 Tb1 H4 H3", bar, f"{root} {root} {low} {high} {mid} {fourth}", power, dur-(1 if bar==112 and at else .14), at)
    if bar>=113:
        chord("H2 H1", bar, f"{fourth} {top}", power+3, dur-.15, at)
        chord(choir, bar, f"{low} {high} {mid} {fourth}", 85, dur-.07, at)
    for j in range(dur):
        play("celli", bar, at+j, .87, (low,high,mid,high)[j%4], power-(10 if j%3 else -5))
        play("middle", bar, at+j+.5, .47, (high,mid,fourth,mid)[j%4], power-6)
    if at == 0:
        play("deep", bar, at, 2.8, midi(root)-12 if midi(root)>=36 else root, power+6)
    play("kettle", bar, at, 1, midi(root)+12 if midi(root)<36 else root, power+6)
    if dur == 6:
        play("kettle", bar, at+3, 1, low, power-10)
    if bar in (109,113) and not at:
        sweep(bar, .08, 2.52, pitches, 83)
# The arch is upside down now. A crescendo collapsing from seven to six,
# then an impossibly short F major chord where the grand arrival should be.
line("I", 117, 106, "D6 G5 F5 E5 D5 C5 B4 | C6 F5 Eb5 D5 C5 Bb4 A4 | Bb5 Eb5 D5 C5 B4 Bb4 | A4! - -:6")
line("II", 117, 101, "B5 D5 C5 B4 A4 G4 F4 | A5 C5 Bb4 A4 G4 F4 Eb4 | G5 C5 Bb4 A4 G4 E4 | F4! - -:6")
line("Cl1", 117, 92, "D5 G4 F4 E4 D4 C4 B3 | C5 F4 Eb4 D4 C4 Bb3 A3 | Bb4 Eb4 D4 C4 B3 Bb3 | A3! - -:6")
line("celli", 117, 101, "G2 D3 G3 F3 E3 D3 B2 | F2 C3 F3 Eb3 D3 C3 A2 | Eb2 Bb2 Eb3 C3 G2 E2 | C3! - -:6")
line("middle", 117, 99, "G3 B3 D4 E4 F4 E4 D4 | F3 A3 C4 D4 Eb4 D4 C4 | Eb3 G3 C4 Eb4 G4 Bb4 | A4! - -:6")
for bar, chord_text in [(117,"G1 G2 D3 G3 B3 D4 F4 B4 D5"), (118,"F1 F2 C3 F3 A3 C4 Eb4 A4 C5"),
                        (119,"Eb2 G2 C3 G3 Bb3 C4 Eb4 G4 Bb4")]:
    chord(brass, bar, chord_text, 108, 2.76 if bar < 119 else 2, 0, "!")
    chord("H4 H3 H2 H1 Tr2 Tr1", bar, " ".join(chord_text.split()[3:]), 103, 1.25, 4 if bar < 119 else 2, "!")
    play("bass", bar, 0, 3.8, chord_text.split()[0], 108)
    if bar<119:
        play("bass", bar, 4, 2.68, chord_text.split()[0], 102)
chord("Tu Tb2 Tb1 "+horns+" Tr2 Tr1", 119, "C2 C3 G3 Bb3 C4 E4 G4 Bb4 E5", 113, 2, 4)
play("bass", 119, 4, 1.95, "C2", 108)
line("kettle", 117, 99, "G2! - - G2! - D3. G2. | F2! - - F2! - C3. F2.")
roll(119, 0, 6, "C3", 74, 116)
chord(brass, 120, "F1 F2 C3 A3 C4 F4 A4 C5 F5", 118, 1, 0, "!")
play("bass", 120, 0, .87, "F1", 115, "!")
play("kettle", 120, 0, .64, "F2", 117)
play("deep", 120, 0, .84, "F1", 118)


# The arrival, almost inaudible, is the very chord we just threw away.
line("H1", 121, 76, "F3:2~ C4:3 D4 E4 F4 | A4:3~ G4 F4:2~ E4 G4 | F4:3 C4 Db4:2 Bb3:2 | A3:3 D4 G3:3 -")
ride("H1", (120.1, 0), (121, -5), (121.7, 0), (122.8, 1), (124.7, 0))
line("H2", 122, 67, "F4:3 E4 D4:2~ C4 E4 | C4:3 A3 Bb3:2 F3:2 | F3:3 A3 D3:3 -")
sustain("bass", 121, "F1", 62, 7.84, 0, (25,81,73))
sustain("celli", 121, "C3", 60, 6.9, 1, (28,78,56))
sustain("middle", 121, "A3", 56, 5.86, 2, (29,72,65))
sustain("II", 121, "E4/B4", 49, 3.8, 4, (25,66,33))
line("concertmaster", 121, 65, "-:4 - D5 E5 F5 | A5:3~ G5 F5:2~ E5 G5 | F5:3 C5 Db5:2 Bb4:2 | A4:3 D5 B4:4")
line("bass", 122, 67, "D2:4 G1:4 | A1:4 Db2:4 | C2:3 F#1 G1:4")
line("celli", 122, 69, "A2:2~ D3 F3 G3:2 C3:2 | F3:2 C3 F3 Bb3:2 F3:2 | C3:3 D3 G2:2 D3:2")
line("middle", 122, 64, "D4:4~ C4:4 | C4:2 A3:2~ F3:4 | A3:3 D4 B3:4")
line("II", 122, 62, "F4:2~ E4 D4 G3:2~ C4 E4 | F4:3 Eb4 Db4:2~ F4:2 | F4:3 A4 G4:2~ F4:2")
line("Fl1", 122, 65, "-:4 G5~ A5 Bb5 D6 | C6:3 A5 Bb5:2 F5:2 | E5:2 F5 F#5 G5:2~ F5 D5")
line("Cl1", 123, 61, "A4:3 F4 Bb4:2 Ab4:2 | G4:3 F#4 G4 A4 B4 -")
line("Cl2", 123, 64, "F4:3 C4 F4:2 Db4:2 | C4:3 D4 B3:2 D4 F4")
for bar, arpeggio in [(122,"D3 A3 C4 E4 F4 A4"),(123,"A2 C3 F3 A3 C4 F4")]:
    sweep(bar, 0, 3.5, arpeggio, 58, length=2.1)
sweep(124, 4, 4, "G2 D3 G3 B3 D4 F4 G4 B4 D5 F5 G5 B5", 63)
roll(124, 4, 4, "G2", 41, 85, 3)

# Double counterpoint. The opening question in C major, the arch beneath
# it in the cellos and lower horns. The choir sustains the shared harmony.
major = "G4~ E5:3~ D5:4 | A4~ C5:3~ B4:4 | G4~ B4:3~ A4:2 E4:2 | F4:3 G4:4 -"
response = "E3:2~ B3:3 C4 D4 E4 | G4:3~ F4 E4:2 D4 F4 | E4:3 B3 C4:2 A3:2 | G3:3 D4 B3:2 C4 D4"
line("I", 125, 94, major)
line("Cl1", 125, 84, major)
line("H1", 125, 94, major, -12)
line("celli", 125, 93, response)
line("H3", 125, 87, response.rsplit(" ", 1)[0]+" -")
line("II", 125, 80, "C4 E4 G4:2~ B4:2 G4 F#4 | F4:2 A4 G4~ D4 D4 G4 B4 | E4:2~ G4 E4~ C4:2 E4 A4 | A4:3 B4:2 A4 G4 F4")
line("middle", 125, 76, "G3:4~ E3:4 | C4:4~ B3:4 | G3:3 B3 E4:2 C4:2 | C4:3 G3:3 A3 B3")
line("bass", 125, 85, "C2:4 E2:4 | F2:4 G2:2 F2:2 | E2:4 A1:4 | D2:3 G1:5")
line("H2", 125, 80, "E3:4~ G3:4 | F3:4~ D3:4 | E3:4~ A2:4 | A2:3 B2:4 -")
line("Fl2", 126, 73, "-:4 D5~ G5 F5 D5 | B4:2~ E5 G5 A5:2 E5 C5 | D5:3~ B4:2 D5 F5 -")
line("tenor", 125, 76, "E3:2 G3:2~ B3:4 | A3:3 C4 D4:3 - | B3:2~ E4:2 C4:2~ A3:2 | D4:3 B3:3 -:2")
for bar, first, second in [(125,"C3 G3 B3 E4","E3 G3 B3 D4"),
                           (126,"F3 A3 C4 F4","G3 B3 D4 G4"),
                           (127,"E3 G3 B3 E4","A2 E3 C4 E4"),
                           (128,"D3 A3 C4 F4","G2 D3 B3 F4")]:
    split = 3 if bar==128 else 4
    chord(choir, bar, first, 74, split, 0, "~")
    chord(choir, bar, second, 77, 8-split-(.86 if bar==128 else 0), split)
play("kettle", 125, 0, 2.45, "C3", 86)
sweep(125, .1, 3.2, "C2 G2 C3 E3 G3 C4 E4 G4 C5 E5", 74)
sweep(127, 4, 3.8, "A2 E3 A3 C4 E4 A4 C5 E5", 71)
line("harp", 128, 74, "D3+A3+F4:3 G2+D3+F4:3 -:2")
# A second evasion. Take the whole phrase up a fourth, back to its minor sixth.
line("I", 129, 99, "C5~ Ab5:3~ G5:4 | D5~ F5:3~ E5:4 | C5~ Eb5:3~ Db5:2 Ab4:2 | Bb4:3 C5:3 D5 Eb5")
line("Tr1", 129, 91, "C4~ Ab4:3~ G4:4 | D4~ F4:3~ E4:4 | C4~ Eb4:3~ Db4:2 Ab3:2 | Bb3:3 C4:3 D4 -")
line("II", 129, 88, "Eb5:3 C5 Eb5:2~ D5 C5 | Bb4:3 D5 C5:3~ G4 | Ab4:2~ C5 Ab4 F4:2 Ab4 Db5 | D5:2 F5 Eb5 D5 C5 B4 C5")
line("middle", 129, 79, "C4:3 Eb4 G4:2 Bb3:2 | F4:2 D4 Bb3 G3:2 C4 E4 | F4:3 Eb4 Db4:2 C4 Ab3 | F3:3 F#3 A3 C4 B3 C4")
line("celli", 129, 92, "Ab2 Eb3 Ab3 C4 Eb4:2 D4 C4 | Bb3:3 F3 E3 G3 C4 E4 | F3 Ab3 C4 Eb4 F4:2 Db4 Ab3 | Bb3 D3 F3 A3 C4 A3 F3 Eb3")
line("bass", 129, 89, "Ab1:4 C2:4 | Bb1:4 E2:4 | F2:4 Db2:4 | Bb1:3 F#1:3 G1:2")
line("Fl1", 129, 84, "C6:2 Ab6 G6 Eb6:2 D6 C6 | Bb5:2~ D6 F6 E6:2 D6 C6 | C6~ Eb6:3~ Db6:2 Ab5:2 | Bb5:3 C6:3 D6 -")
line("Fl2", 129, 78, "Ab5:2 Eb6 C6 G5:2 Bb5 Ab5 | F5:2~ Bb5 D6 C6:2 B5 G5 | Ab5~ C6:3~ Ab5:2 F5:2 | F5:3 A5:3 -:2")
for bar, basses, high in [
    (129, "Ab2 Eb3 Ab3 C4", "C3 G3 C4 Eb4"), (130, "Bb2 F3 Bb3 D4", "E3 G3 C4 E4"),
    (131, "F3 Ab3 C4 Eb4", "Db3 F3 Ab3 Db4"), (132, "Bb2 F3 Ab3 D4", "F#3 A3 C4 Eb4")]:
    split = 3 if bar==132 else 4
    chord(horns, bar, basses, 88, split)
    chord(horns, bar, high, 94, 8-split if bar!=132 else 3, split)
    chord(choir, bar, basses, 81, split)
    chord(choir, bar, high, 85, 8-split if bar!=132 else 3, split)
play("deep", 129, 0, 2.6, "Ab1", 84)
roll(132, 0, 8, "D2", 45, 99, 3)
sweep(132, 4, 4, "D3 F#3 A3 C4 D4 Eb4 G4 B4 D5 F5 G5 B5", 75)

# The twelfth bell. Let the original minor third return through the major one.
# The basses climb beneath the two melodies and the second violins spin triplets.
line("I", 133, 108, """
    Eb5:2~ G5:2 Bb5:2~ C6 D6 | C6:3 A5 G5:2 F5 D5 |
    G5:2 Bb5:2~ C6:2 Ab5 Eb5 | F5:3 G5:2 A5 B5 D6
""")
line("Tr1", 133, 108, "G4~ Eb5:3~ D5:4 | A4~ C5:3~ B4:4 | G4~ Bb4:3~ Ab4:2~ Eb4:2 | F4:3 G4:4 -")
line("Tr2", 133, 102, "Eb4~ C5:3~ Bb4:4 | F4~ A4:3~ G4:4 | D4~ G4:3~ Eb4:2~ C4:2 | D4:3 B3:4 -")
ask("H1", 133, 113, -12)
line("H2", 133, 106, "Eb3 C4:3~ Bb3:4 | F3~ A3:3 G3:4 | D3~ G3:3~ Eb3:2~ C3:2 | D3:3 D3:4 -")

# Stagger breaths in the little gaps between the brass statements.
line("Fl1", 133, 91, "G5 C6 Eb6:2~ D6:2 Bb5 D6 | F6:3 E6 D6:2 B5 - | Bb5 D6 G6:2 Eb6:2 C6 Ab5 | A5:3 B5:2 C6 D6 F6")
line("Fl2", 133, 86, "Eb5 G5 C6:2 Bb5:2 F5 Bb5 | C6:3 A5 G5:2 F5 D5 | G5 Bb5 D6:2~ C6:2 Ab5 Eb5 | F5:3 G5:2 A5 B5 -")
line("Cl1", 133, 91, "Eb4 G4 C5 Eb5 F5 D5 Bb4 D5 | C5 A4 F4 A4 D5 B4 G4 D4 | G4 Bb4 D5 G5 Eb5 C5 Ab4 - | D4 A4 C5 B4 D5 F5 G5 B5")
line("Cl2", 133, 87, "G3 C4 Eb4 G4 Bb4 F4 D4 F4 | A4 F4 C4 F4 G4 D4 B3 - | D4 G4 Bb4 D5 C5 Ab4 Eb4 C4 | A3 F4 A4 G4 B4 D5 F5 -")
line("tenor", 133, 94, "C4:4 Bb3:4 | A3:4~ B3:4 | Bb3:2 G3:2 Ab3:2 Eb3:2 | F3:3 G3:4 -")
line("celli", 133, 104, "Eb3:2 G3 C4 D4:2~ F3 Bb3 | C4:2 A3 F3 G3 B3 D4 F4 | G3:2~ Bb3 D4 Eb4:2 Ab3 C4 | D4:2 A3 B3 G3 D3 G3 B3")
line("middle", 133, 96, "G3 C4:3~ D4 F4 D4 Bb3 | A3 C4 F4 E4 D4:2 B3 G3 | Bb3:2 D4 G4 C4:4 | A3:3 D4:2~ F4 D4 B3")
apex = [
    # basses, lower brass, choir, revolving figure
    (133, "G1 C3 G3 C4 Eb4", "C3 G3 C4 Eb4", "G4 C5 Eb5"),
    (133, "D2 Bb2 F3 Bb3 D4", "Bb2 F3 Bb3 D4", "F4 Bb4 D5"),
    (134, "A1 F3 C4 C4 F4", "F3 A3 C4 F4", "F4 A4 C5"),
    (134, "B1 G2 D3 B3 D4", "G2 D3 B3 G4", "G4 B4 D5"),
    (135, "G1 G2 D3 G3 Bb3", "G2 D3 Bb3 D4", "G4 Bb4 D5"),
    (135, "Ab1 Ab2 Eb3 Ab3 C4", "Ab2 Eb3 C4 Eb4", "Ab4 C5 Eb5"),
    (136, "D2 D3 A3 C4 F4", "D3 A3 C4 F4", "F4 A4 C5"),
    (136, "G1 G2 D3 B3 F4", "G2 D3 B3 F4", "G4 B4 D5"),
]
for j,(bar,foundation,vocals,figure) in enumerate(apex):
    pos = 4*(j%2)
    root = foundation.split()[0]
    chord("bass Tb2 Tb1 H4 H3", bar, foundation, 105, 4, pos)
    chord(choir, bar, vocals, 97, 3.92, pos)
    sustain("Tu", bar, root, 105, 3.5, pos)
    play("kettle", bar, pos, 1.35, midi(root)+12 if midi(root)<36 else root, 107 if pos==0 else 89)
    if pos==0:
        play("deep", bar, pos, 2.45, root, 106)
        sweep(bar, .11, 2.14, foundation+" "+figure, 85)
    pitches = figure.split()
    for k,index in enumerate([0,1,2,1,2,1]):
        play("II", bar, pos+k*2/3, .61, pitches[index], 86+(14 if k%3==0 else 0))
        if pos and k%2==0:
            play("harp", bar, pos+k*2/3, 1.38, pitches[index], 88-k)
        elif not pos and k%2:
            play("marimba", bar, pos+k*2/3, .62, midi(pitches[index])-12, 72+k)
# Three massive breaths, each starting a little higher. Wind the pulse up
# through the held brass, then let one G outlive every other pitch.
for bar, roots, upper, crown, words, notes in [
    (137, "Ab1 Ab2 Eb3 Ab3 C4 Eb4 G4 C5 Eb5", "Eb4 G4 C5", "C6", "Ab2 Eb3 C4 G4", "Ab2 Eb3 Ab3 C4 Eb4 G4 C5 Eb5"),
    (138, "Bb1 Bb2 F3 Bb3 D4 F4 A4 D5 F5", "F4 A4 D5", "D6", "Bb2 F3 D4 A4", "Bb2 F3 Bb3 D4 F4 A4 D5 F5"),
    (139, "D2 A2 D3 A3 C4 D4 F#4 C5 F#5", "F#4 A4 C5", "D6", "D3 A3 C4 F#4", "D3 A3 D4 F#4 A4 C5 D5 F#5"),
]:
    power = 106 + (bar-137)*4
    sustain("bass", bar, roots.split()[0], power, 7.72)
    chord(brass, bar, roots, power, 6.95, swell=(102,124,111))
    chord(choir, bar, words, power-6, 7.68, swell=(88,124,108))
    sustain("II", bar, "/".join(upper.split()[1:]), power-5, 7.9)
    for i, key in enumerate(notes.split()):
        play("celli", bar, i, .95, midi(key)-(12 if i>=6 else 0), power-3 if i%2==0 else power-16)
        play("middle", bar, i, .8, midi(upper.split()[i%3])-12, power-8 if i%2==0 else power-18)
    sustain("Fl1", bar, crown, power-16, 5.84)
    sweep(bar, 0, 3.7, notes, 87)
    play("deep", bar, 0, 2.7, roots.split()[0], 109)
    if bar!=139:
        play("kettle", bar, 0, 1.15, midi(roots.split()[0])+12, 108)
        play("kettle", bar, 6, 1.1, midi(roots.split()[0])+12, 96)
# A single bow moves at twice the speed of the section, climbing through
# the firsts as they descend. The D7 scale breaks at its summit.
for bar, arpeggio in [
    (137, "Eb4 G4 Ab4 Bb4 C5 Eb5 G5 Ab5 Bb5 C6 Bb5 Ab5 G5 Eb5 C5 G4"),
    (138, "F4 A4 Bb4 C5 D5 F5 A5 Bb5 C6 D6 C6 Bb5 A5 F5 D5 A4"),
    (139, "F#4 A4 C5 D5 F#5 E5 D5 C5 D5 E5 F#5 G5 A5 B5 C6 E6"),
]:
    for j,key in enumerate(arpeggio.split()):
        play("concertmaster", bar, j/2, .5, key, 100-j%4*4+(bar-137)*4, "~" if j%4!=3 else "")
    if bar!=139:
        sweep(bar, 4.12, 3.64, " ".join(arpeggio.split()[8:]), 86)
sweep(139, 4.1, 3.8, "D4 F#4 A4 C5 D5 F#5 A5 C6 D6 F#6 A6 C7", 83)
line("concertmaster", 140, 101, "D6:3~ B5 G5:3 -")
line("I", 137, 113, "C6:3~ Bb5 Ab5:2 G5 Eb5 | D6:3~ C6 Bb5:2 A5 F5 | F#5:2~ A5:3 C6 D6 E6 | D6:3~ B5 G5:3 -")
line("Fl2", 137, 89, "Eb5~ Ab5 C6 Eb6 G6:2 Eb6 C6 | F5~ Bb5 D6 F6 A6:2 F6 D6 | A5:2 C6 D6 F#6:3 E6 | D6:4 -:4")
line("Cl1", 137, 94, "C5:3~ Bb4 Ab4:2 G4 Eb4 | D5:3~ C5 Bb4:2 A4 - | F#4:2~ A4:3 C5 D5 E5 | D5:3~ B4 G4:3 -")
line("Cl2", 137, 91, "Eb4:2~ G4 Ab4 C5:2 Bb4 G4 | F4:2~ A4 Bb4 D5:2 C5 A4 | A4:3 F#4 D4:2 A4 C5 | B4:3 G4 -:4")
roll(139, 0, 8, "D2", 69, 118)
chord(brass, 140, "G1 G2 D3 G3 B3 D4 G4 B4 D5", 113, 3.74, swell=(121,110,56))
chord(choir, 140, "G2 D3 B3 G4", 102, 4.7, swell=(111,76,33))
chord("bass celli middle II", 140, "G1 G2 D4 G4", 109, 5.83, swell=(112,81,22))
sustain("Fl1", 140, "G6", 88, 3.72)
play("kettle", 140, 0, 2.3, "G2", 116)
play("deep", 140, 0, 2.6, "G1", 112)

# A much smaller space. Same twelve notes, changed bass. No glockenspiel
# doubling the clarinet here. There is only one bell left.
ask("Cl1", 141, {141:69,142:67,143:63,144:58})
ride("Cl1", (139, -2), (141, 1.8), (143, 1.5), (144.86, 0), (145, -1), (146, -7))
line("solo_cello", 141, 57, "Eb3:4~ D3:4 | C3:4~ B2:4 | C3:2 Bb2:2~ Ab2:4 | F2:3 G2:3 -:2")
line("concertmaster", 141, 49, "-:4 Bb4:4~ | A4:4 G4:4 | Eb4:4~ C4:3 - | -:8")
line("guitar", 141, 52, "Eb3+Bb3:3 - D3+G3:3 - | C3+E3:3 - B2+D3:3 - | C3+G3:3 - Ab2+Eb3:3 - | F2+C3:3 G2+D3:2 -:3")
sustain("clay", 143, "Eb5", 46, 3.6, 4, (21,51,19))
sustain("H1", 144, "B3", 50, 3.15, 3, (31,60,21))
# XIII. Answer with a single C. Delay the major third until the bell has rung.
sustain("Cl1", 145, "C4", 55, 5.48, 0, (73,67,17))
sustain("solo_cello", 145, "C3", 57, 6.2, 0, (58,68,16))
sustain("bass", 145, "C2", 50, 6.4, 0, (38,58,18))
sustain("II", 145, "G4", 48, 5, .45, (21,61,17))
sustain("middle", 145, "E4", 47, 4.74, 1.26, (24,56,17))
chord(choir, 145, "C3 G3 C4 E4", 52, 4.96, 1.1, swell=(21,62,18))
sustain("concertmaster", 145, "D5", 44, 2.55, 2.1, (20,46,16))
play("harp", 145, .09, 4.25, "C2+G2", 60)
play("harp", 145, 1.32, 3.1, "E4+G4", 49)


# Balance the changing orchestration. These are dB rides between bar positions.
# The same glockenspiel has to carry both across a lone clarinet and across
# eighteen brass. For the last return, let the trumpets take the foreground,
# save the full basses for the three rising chords, then leave the hall empty.
ride("bell", (1, -.25), (13, 1.6), (25, -2.3), (37, -.5), (49, 2.8), (61, -2.4),
     (73, -1.6), (85, -.8), (97, 1), (109, 4), (121, -2), (133, 3.9), (145, -1.5))
ride("concertmaster", (5, -.8), (6.4, -1.3), (8, .25), (24, 0), (62, -2.7), (65, -2.7),
     (76, 0), (85, .5), (121, -.5), (125, -.3), (137, 2.4), (139, 3.25), (140, 1.25), (141, -1), (144, -3.2), (145, -3.5))
ride("I", (8, 0), (9, 2), (12, 1), (13, 1.4), (17, .5), (20, 0),
     (49, 0), (53, -1.5), (56, .5), (60, 0), (69, -1), (71, .5), (77, -.6),
     (85, 0), (92, 0), (93, 1), (97, -.5), (109, 0), (115, -.6),
     (119, 0), (125, 1.7), (128.5, 2.2), (129, 1), (133, -1), (136.8, -.4), (139, 1))
ride("II", (1, -.8), (5, -2.2), (9, -1), (13, 1.2), (17, -.3), (25, 0), (31, 1), (33, 0),
     (57, 0), (59, -1.4), (65, 0), (89, 2), (97, -.5), (130, -.5), (133, 1), (137, -.5), (145, -1.4))
ride("middle", (1, 0), (10, 0), (12, 1), (17, -1), (25, -.5), (45, 0), (49, -1.6),
     (53, -3.4), (56, -2.3), (60, 0), (89, 1.5), (97, -.5), (109, 0),
     (119, -1), (125, 0), (133, -2.2), (137, -1), (141, 0), (145, 1.8))
ride("celli", (9, 0), (13, -.8), (19, -1), (21, .5), (29, -1.5), (32, 0),
     (49, 1), (55, 0), (59, -1.5), (67, 0), (89, 2), (97, -.7), (109, -.5),
     (115, -1), (117, -2.8), (120, 0), (125, -.25), (128.6, -1.6),
     (130, -.5), (133, -3), (136, -2.5), (137, -.5), (139, -.5))
ride("bass", (1, 1.9), (12, 2.2), (20, .8), (24, 2.4), (32, 1.8), (48, .5), (59, 0),
     (65, 2), (69, 1.8), (85, 3), (97, 2.3), (108, .5), (120, .25),
     (121, 3.5), (128, 1.6), (132, .5), (133, -.5), (137, 1.2), (145, 3))
ride("H2 H3 H4", (1, 0), (17, -1), (21, 0), (49, -.8), (59, 0),
     (109, -1), (117, 0), (125, .6), (129, -.3), (133, -1.5), (137, .2))
ride("H1", (1, 0), (17, .5), (21, 0), (49, 1.4), (54, .7), (60, 0),
     (109, .5), (117, 0), (125, 1.6), (128, 1.8), (129, 0), (133, 1.8), (137, 0))
ride("Tr1", (1, .6), (49, 1.3), (52.8, 3.1), (56, 1.8), (59, 1.4),
     (97, 1.6), (109, 3.2), (116, 2.7), (120, 1), (129, 3), (133, 4.3),
     (135.6, 4.5), (136.9, 3.3), (137.2, 1.7), (139, 1.4))
ride("Tr2", (1, .5), (49, 1.9), (60, .8), (109, 2), (119, 1.2), (133, 1.9), (137, .6))
ride("Tb1 Tb2 Tu", (1, .3), (49, 1), (53, 1.6), (59, 1.5), (109, .7),
     (119, 1.2), (133, .4), (136.8, .6), (137, 1.6), (139, 1.6))
ride("tenor", (78, -2), (89, -2.8), (93, -3), (96, -2), (125, -1.7), (132, -3.5), (133, -6.4))
ride("guitar", (1, .5), (37, 1), (61, -.5), (66, -.5), (85, 1), (141, -.6))
ride("harp", (1, 0), (13, 1), (37, .1), (49, 1.5), (61, -.5),
     (85, .5), (109, 1), (121, 0), (129, 1), (133, 2.5), (140, 0), (145, -1))
ride("kettle", (1, 0), (49, -.25), (57, -.8), (59, -2.3), (60, 0), (100, 0),
     (109, -.8), (118, -1.3), (119, -2.7), (120, 0), (133, .5), (139, -1.6), (140, .3))
ride("marimba", (25, -1.6), (27, -2.1), (33, -1), (41, -1.5), (49, 0), (85, -.7), (129, 2), (137, 2))
ride("clay", (70, 0), (76, 0), (82, 3), (93, 3), (142, 0))

# Longer arcs across the individual bows and breaths, in dB ahead of the hall.
dynamics = [
    (1,-.4), (3.4,-.7), (4.8,-1.8), (5,-.75), (6.4,.15), (8.85,-1.7),
    (9,-1.1), (12.55,-.6), (13,.2), (16,-.8), (17,-.4), (19.8,.5), (21,-1.5),
    (25,-2.6), (27,-1.5), (32,-.25), (36.6,.25), (37,-1.7), (41,-1.9),
    (44,.1), (45,-1.1), (48,.15), (49,-.65), (53,-.7), (54.75,-1.75),
    (58.8,-.25), (59.5,-.7), (60,.3), (60.56,.3),
    (61,-2.8), (62,-2), (64.85,-2.3), (65,-1), (66,-1.4), (68.8,-2.1),
    (69,-.8), (70.6,.35), (71.75,-.3), (72.8,-2.6), (73,-1.9), (75.3,.6),
    (76.85,-2), (78,-.2), (79.6,.3), (81,-2.2), (84.6,-3.3),
    (85,-2.2), (87,.1), (89,-1.7), (92,-.9), (95,-.35), (96.8,-1), (97,-.7),
    (101,-1.25), (104,.4), (105,-.5), (108.9,.3),
    (109,-1.35), (112.6,-1.9), (113,-1.1), (116,-.4), (117,-.7), (119.8,.1), (120,.35),
    (120.25,.35), (121,-2.6), (122,-1.4), (123.5,-.45), (124.6,-1.8), (125,-.65),
    (126.6,-.1), (128.7,-1.4), (129,-.7), (131,-1.5), (132.97,-.15),
    (133,-.15), (134.5,-1.4), (136.8,-.45), (137,.12), (138,.55), (139.86,1.35),
    (140,.94), (140.63,-.5), (141,-2.2), (142.55,-1.9), (144.85,-3), (145,-1.4), (146,-3.8),
]

# fmt: on
# Performance. Separate the players without randomising the harmony or the
# conductor. A slur actually crosses the next note-on, engaging ChimeraX legato.
plucked = {"glock", "nylon", "harp", "marimba", "hang", "timpani"}


def clamp(value, lo=1, hi=127):
    return min(hi, max(lo, round(value)))


def expression(t0, t1, shape):
    """Three control points joined by smooth S curves, sampled at about 30 ms."""
    peak = t0 + 0.58 * (t1 - t0)
    for begin, end, a, b in ((t0, peak, shape[0], shape[1]), (peak, t1, shape[1], shape[2])):
        steps = min(1 + abs(round(b - a)), max(1, round((end - begin) * 9)))
        for j in range(steps):
            z = j / steps
            yield begin + (end - begin) * z, clamp(a + (b - a) * z * z * (3 - 2 * z))
    yield t1, clamp(shape[2])


def bow_and_breath(name, kind, gestures):
    """Match the fader to the written hairpins. Use a fresh seed so edits
    here never change the underlying performance or the stem cache.
    """
    if kind in plucked:
        return []
    rng = Random("phrasing/" + name)
    points = []
    for j, (time, attack, dur, key, vel, art, swell, speed) in enumerate(gestures):
        length = time + dur - attack
        seconds = length / speed
        if seconds < 0.38 or "." in art or "!" in art:
            if points and points[-1][1] != 0:
                points.append((attack + 0.2 * dur, 0))
            continue
        next_time = gestures[j + 1][0] if j + 1 < len(gestures) else 1e6
        breathe = "," in art or next_time - time - dur > speed * 0.10
        intensity = min(1, (seconds - 0.32) / 0.72) * rng.uniform(0.86, 1.14)
        # Attacks come into focus at different points within a section.
        # Taper before a rest, and carry the bow through a slur.
        crest = rng.uniform(0.36, 0.58) if not breathe else rng.uniform(0.33, 0.51)
        start = -1.65 if vel < 88 else -0.6
        end = -6.2 if breathe else (-0.38 if "~" in art else -2.4)
        if kind == "sax":
            start, end = -0.3, end * 0.46
        if vel >= 99:
            end *= 0.69
        if swell:
            a, b, c = swell
            start = max(-8, 0.145 * (a - b))
            end = max(-11, min(end, 0.152 * (c - b)))
            crest = rng.uniform(0.48, 0.63)
        for t, db in [
            (0, start),
            (crest * 0.60, 0.35),
            (crest, 1.25),
            (0.73, 0.35),
            (0.90, end * 0.62),
            (0.975, end),
        ]:
            points.append((attack + t * length, round(db * intensity, 2)))
    return points


def perform(staff, count, seat):
    kind, _, gain, left, right, eq, overrides = desks[staff]
    name = f"{staff}_{seat + 1:02}" if count > 1 else staff
    rng = Random("bell/" + name)
    pan = left + (right - left) * seat / max(1, count - 1)
    bowed = kind in {"violin", "cello"}
    choir_voice = kind == "choir"
    delay = rng.uniform(0.002, 0.022 if bowed or choir_voice else 0.014) if count > 1 else 0.005
    if choir_voice:
        delay += 0.008
    tune = rng.uniform(-5.4, 5.4) if count > 1 else 0
    params = {"reverb_mix": 0.12, "humanize": rng.uniform(0.14, 0.31)}
    if bowed:
        params.update(
            bow_pos_beta=rng.uniform(0.09, 0.142),
            vibrato_rate=rng.uniform(4.75, 6.05),
            vibrato_depth=rng.uniform(10, 18) if count > 1 else 18.0,
        )
    elif kind in {"trumpet", "trombone", "horn", "tuba", "choir"}:
        params.update(vibrato_rate=rng.uniform(4.4, 5.6), vibrato_depth=rng.uniform(4, 11))
    params.update(overrides)
    params["fine_tune_ct"] = round((tune + params.get("fine_tune_ct", 0)) * 2) / 2
    settings = {
        "gain": gain + rng.uniform(-0.45, 0.45),
        "pan": pan,
        "eq": eq,
        "ride": sorted(rides[staff]),
        "params": {k: round(v, 3) for k, v in params.items()},
    }
    gestures = []
    for time, duration, keys, vel, art, swell in sorted(parts[staff], key=lambda event: event[0]):
        index = bisect_right(starts, time + 1e-8) - 1
        speed = bpm[index] / 30
        offset = max(0, delay + rng.uniform(-0.005, 0.006)) * speed
        if kind in plucked:
            offset *= 0.45
        if time == 0 and staff == "Cl1":
            # The clarinet grows out of the first toll, after its transient.
            offset += 0.29
        key = keys[seat % len(keys)]
        vel = clamp(vel + 9 * (">" in art) + 6 * ("!" in art) + rng.randint(-3, 3))
        gestures.append((time, time + offset, duration, key, vel, art, swell, speed))
    played, controls = [], []
    for j, (time, attack, dur, key, vel, art, swell, speed) in enumerate(gestures):
        end = time + dur
        if kind in plucked:
            release = attack + dur * (0.48 if "." in art else 0.94)
            # Let the VST determine ringing. Only one key-down per repeated pitch.
            for _, future, _, pitch, *_ in gestures[j + 1 :]:
                if future > release + 0.12:
                    break
                if pitch == key:
                    release = min(release, future - 0.022)
                    break
        else:
            next_time, next_attack, _, next_key = gestures[j + 1][:4] if j + 1 < len(gestures) else (1e6, 1e6, 0, 0)
            if next_time < end - 0.001:
                raise ValueError(f"{staff} overlaps at eighth {next_time}, bar {bisect_right(starts, next_time)}")
            legato = "~" in art and abs(next_time - end) < 0.001 and key != next_key
            if legato:
                release = next_attack + speed * rng.uniform(0.006, 0.016)
            elif "." in art or "!" in art:
                release = attack + (0.43 if "." in art else 0.68) * dur * rng.uniform(0.9, 1.08)
            else:
                breath = "," in art or next_time > end + 0.15
                gap = rng.uniform(0.082, 0.18) if breath else rng.uniform(0.012, 0.036)
                release = min(end, next_attack) - min(speed * gap, dur * (0.22 if breath else 0.1))
            release = max(attack + 0.05, release)
            # Shape each bow or breath. Leave room for winds to taper before
            # rests. The expression controller acts on timbre inside the VST.
            level = min(123, 44 + 0.73 * vel)
            if swell is None and dur >= 2.45:
                swell = (level - 9, level + 5, level - (8 if legato else 21))
            if swell:
                controls.extend(expression(attack, min(release, next_attack) - 0.015, swell))
            else:
                controls.append((attack, clamp(level)))
        bar = bisect_right(starts, attack)
        played.append((name, bar, attack - starts[bar - 1], release - attack, key, vel))
    settings["envelope"] = bow_and_breath(name, kind, gestures)
    return name, settings, played, controls


def realize():
    score = {
        "title": "The Thirteenth Bell",
        "bpm": bpm,
        "meters": meters,
        "pulses": pulses,
        "sections": sections,
        "folder": "bell",
        "stem_format": "flac",
        "tail": 4,
        "players": {},
        "mix": {},
        "notes": [],
        "cc11": {},
        "dynamics": dynamics,
        "room": {
            "size": 0.84,
            "damping": 0.49,
            "wet": 0.234,
            "predelay": 0.029,
            "highpass": 145,
            "reflections": [(0.012, 0.085), (0.019, 0.072), (0.027, 0.049), (0.039, 0.038)],
            "eq": [(110, 1.85, 0.64), (480, -1.85, 0.71), (2280, 0.8, 0.67), (5750, 2.4, 0.6)],
            "compression": {"threshold_db": -10, "ratio": 1.55, "attack_ms": 36, "release_ms": 210},
        },
    }
    for staff, (kind, count, *_) in desks.items():
        for seat in range(count):
            name, settings, notes, controls = perform(staff, count, seat)
            score["players"][name] = kind
            score["mix"][name] = settings
            score["notes"].extend(notes)
            score["cc11"][name] = controls
    return score


score = realize()
