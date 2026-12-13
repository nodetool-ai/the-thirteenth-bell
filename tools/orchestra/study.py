#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["verovio==6.4.1", "reportlab>=4", "pypdf>=5"]
# ///
"""Engrave The Thirteenth Bell from the unexpanded desks in bell.py.

The performance and picture timeline are authoritative for exact time. This
study edition reunites the desks, regularises ornamental time, and shows rolls
as tremolos. The PDF uses Verovio and rsvg-convert. XML needs only Python.
"""

import argparse
import io
import json
import subprocess
import xml.etree.ElementTree as ET
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import bell

TITLE = bell.score["title"]
ROOT = Path(__file__).resolve().parents[2]
U = 120  # divisions per eighth
GROUPS = [
    [
        ("Fl1", "Flute 1", "Fl. 1", "G"),
        ("Fl2", "Flute 2", "Fl. 2", "G"),
        ("clay", "Ocarina", "Ocar.", "G"),
        ("Cl1", "Clarinet 1", "Cl. 1", "G"),
        ("Cl2", "Clarinet 2", "Cl. 2", "G"),
        ("tenor", "Tenor saxophone", "T. sax.", "G8"),
    ],
    [
        ("H1", "Horns 1–2", "Hn. 1–2", "G"),
        ("H2", "Horns 3–4", "Hn. 3–4", "G"),
        ("H3", "Horns 5–6", "Hn. 5–6", "F"),
        ("H4", "Horns 7–8", "Hn. 7–8", "F"),
        ("Tr1", "Trumpets 1–2", "Tpt. 1–2", "G"),
        ("Tr2", "Trumpets 3–4", "Tpt. 3–4", "G"),
        ("Tb1", "Trombones 1–2", "Tbn. 1–2", "F"),
        ("Tb2", "Trombones 3–4", "Tbn. 3–4", "F"),
        ("Tu", "Tubas 1–2", "Tba.", "F"),
    ],
    [
        ("kettle", "Timpani", "Timp.", "F"),
        ("deep", "Low timpani", "L. timp.", "F8"),
        ("dome", "Handpan", "Handp.", "G8"),
        ("marimba", "Marimba", "Mar.", "G8"),
        ("bell", "Glockenspiel", "Glock.", "G"),
    ],
    [("harp_r", "Harp", "Hp.", "G"), ("harp_l", "Harp, lower", "Hp. (L)", "F")],
    [("guitar", "Nylon guitar", "Gtr.", "G8")],
    [
        ("S", "Sopranos", "S.", "G"),
        ("A", "Altos", "A.", "G"),
        ("T", "Tenors", "T.", "G8"),
        ("B", "Basses", "B.", "F"),
    ],
    [
        ("concertmaster", "Solo violin", "Solo vn.", "G"),
        ("I", "Violins I", "Vn. I", "G"),
        ("II", "Violins II", "Vn. II", "G"),
        ("middle", "Inner strings", "Inner", "C"),
        ("solo_cello", "Solo cello", "Solo vc.", "F"),
        ("celli", "Cellos", "Vc.", "F"),
        ("bass", "Low strings", "Low str.", "F8"),
    ],
]
KEYS = {
    1: -3,
    25: -2,
    37: -1,
    41: -4,
    45: -3,
    55: 1,
    61: 1,
    73: 0,
    77: -3,
    85: -6,
    89: -3,
    97: -4,
    105: -3,
    117: -1,
    125: 0,
    129: -3,
    145: 0,
}
FLATS = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
SHARPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
ROLLS = {12, 19, 48, 59, 108, 119, 124, 132, 139}
TYPES = {
    960: ("whole", 0),
    720: ("half", 1),
    480: ("half", 0),
    360: ("quarter", 1),
    240: ("quarter", 0),
    180: ("eighth", 1),
    120: ("eighth", 0),
    60: ("16th", 0),
    30: ("32nd", 0),
}
# Notation grids for free harp flourishes. Start, number of notes, total eighths.
SWEEPS = {
    4: [(6, 6, 2)],
    8: [(0, 5, 4), (5, 8, 3)],
    12: [(4, 12, 4)],
    17: [(0, 12, 4)],
    19: [(4, 12, 4)],
    67: [(0, 5, 3)],
    70: [(0, 8, 4)],
    77: [(0, 6, 3)],
    79: [(0, 10, 5)],
    124: [(4, 12, 4)],
    125: [(0, 10, 4)],
    127: [(4, 8, 4)],
    132: [(4, 12, 4)],
    137: [(0, 8, 4), (4, 8, 4)],
    138: [(0, 8, 4), (4, 8, 4)],
    139: [(0, 8, 4), (4, 12, 4)],
}
for measures, spec in [
    ([5, 6, 7, 122, 123], (0, 6, 4)),
    ([49, 53, 55, 57], (0, 4, 1)),
    ([98, 100, 102, 104], (0, 3, 3)),
    ([109, 113], (0, 6, 3)),
    ([133, 134, 135, 136], (0, 8, 2)),
]:
    for bar in measures:
        SWEEPS[bar] = [spec]


def spell(key, bar):
    pc = key % 12
    spelling = FLATS[pc]
    if 55 <= bar <= 72 or bar in {10, 11, 101, 124, 125, 132, 139}:
        spelling = SHARPS[pc]
    if pc == 6 and (bar in {2, 19, 22, 32, 74, 80, 110} or 25 <= bar <= 36):
        spelling = "F#"
    if pc == 1 and bar in {31, 32, 35, 36, 37}:
        spelling = "C#"
    if pc == 11 and bar in {7, 53, 54, 85, 87, 100, 103, 104, 105}:
        spelling = "Cb"
    if pc == 10 and bar in {10, 11, 132}:
        spelling = "Bb"
    if pc == 3 and bar in {132, 139}:
        spelling = "Eb"
    return spelling[0], spelling.count("#") - spelling.count("b"), key // 12 - 1 + (spelling == "Cb")


@dataclass
class Entry:
    time: int
    length: int
    keys: tuple = ()
    velocity: int = 0
    art: str = ""
    tie_in: bool = False
    tie_out: bool = False
    tuplet: tuple = ()
    slur: str = ""
    beam: str = ""


def raw_parts():
    tracks = defaultdict(lambda: defaultdict(list))
    for staff, part in bell.parts.items():
        bybar = defaultdict(list)
        for t, dur, keys, vel, art, _ in sorted(part, key=lambda event: event[0]):
            bar = bisect_right(bell.starts, t + 0.00001)
            pos = t - bell.starts[bar - 1]
            bybar[bar].append((pos, dur, keys, vel, art))
        for bar, events in bybar.items():
            span = bell.lengths[bar - 1] * U
            if staff == "kettle" and bar in ROLLS:
                start = round(events[0][0] * U)
                assert len({n[2] for n in events}) == 1
                tracks[staff][bar].append(Entry(start, span - start, events[0][2], events[0][3], "roll"))
                continue
            gestures = {}
            if staff == "harp":
                for pos, count, length in SWEEPS.get(bar, []):
                    ids = [
                        i
                        for i, (p, d, *_) in enumerate(events)
                        if pos - 0.001 <= p < pos + length + 0.005
                        and (d == 1.6 or bar in {4, 5, 6, 7, 8, 67, 122, 123} and d in {0.87, 2.2, 2.9, 2.1})
                    ]
                    if len(ids) != count:
                        raise ValueError(f"Harp bar {bar}, sweep at {pos}: {ids}")
                    for j, i in enumerate(ids):
                        gestures[i] = (pos * U + j * U * length // count, U * length // count)
            for i, (p, d, keys, vel, art) in enumerate(events):
                triplet = 133 <= bar <= 136 and staff in {"II", "marimba", "harp"}
                if i in gestures:
                    start, duration = gestures[i]
                elif triplet and (staff != "harp" or p >= 4):
                    start, duration = round(p * U), 160 if staff == "harp" else 80
                else:
                    start = round(p * 2) * 60 if abs(p % 1 - 0.5) < 0.065 else round(p) * U
                    # Keep real sixteenths. Lengths just shy of the beat are performed releases.
                    if d in {1.5, 0.5, 0.46, 0.47}:
                        duration = round(d * 2) * 60
                    elif staff == "II" and bar == 145:
                        duration = (
                            6 * U - start
                        )  # enter a sixteenth after the bass, sustain through beat three
                    else:
                        duration = max(U, round(d) * U)
                for key in keys:
                    name = staff
                    if staff == "harp":
                        name = "harp_r" if key >= 60 else "harp_l"
                    tracks[name][bar].append(Entry(start, min(span - start, duration), (key,), vel, art))
    return tracks


# Pin tuplets to their beat group even if a run changes hands.
RATIOS = {40: (3, 2), 80: (3, 2), 160: (3, 2), 45: (4, 3), 48: (5, 4), 72: (5, 3), 96: (5, 4)}


def irregular(staff, bar):
    runs = []
    if 133 <= bar <= 136:
        if staff == "II":
            runs.append((0, 12, 80))
        if staff == "marimba":
            runs.append((0, 6, 80))
        if staff.startswith("harp"):
            runs.append((4 * U, 3, 160))
    if staff.startswith("harp"):
        for t, n, length in SWEEPS.get(bar, []):
            unit = length * U // n
            if unit in RATIOS:
                runs.append((t * U, n, unit))
    for start, n, d in runs:
        count, normal = RATIOS[d]
        for j in range(0, n, count):
            yield start + j * d, count, normal, d


def partition(total, t, rest):
    while total:
        for size in TYPES:
            if size > total:
                continue
            if rest:
                if t % U and size > U - t % U:
                    continue
                if size > U and t % (2 * U):
                    continue
                if t and t % (4 * U) and size > 2 * U:
                    continue
            if not rest and t % U and size > U - t % U and (size + t) % U:
                continue
            if not rest and total > 4 * U and t % (4 * U) and size > 4 * U - t % (4 * U):
                continue
            yield t, size
            t += size
            total -= size
            break
        else:
            raise ValueError(f"Unrepresentable rhythm at {t} with {total} left")


def notate(staff, bar, raw):
    span = bell.lengths[bar - 1] * U
    at = {}
    for e in raw:
        if e.time in at:
            chord = at[e.time]
            chord.keys = tuple(sorted(set(chord.keys + e.keys)))
            chord.length = min(chord.length, e.length)
        else:
            at[e.time] = Entry(e.time, e.length, e.keys, e.velocity, e.art)
    for start, count, normal, d in irregular(staff, bar):
        if not any(start <= time < start + count * d for time in at):
            continue
        for j in range(count):
            time = start + j * d
            e = at.setdefault(time, Entry(time, d))
            e.length = d
            e.tuplet = (count, normal, j)
    entries = []

    def rest(a, b):
        for t, d in partition(b - a, a, True):
            entries.append(Entry(t, d))

    pos = 0
    events = sorted(at.values(), key=lambda x: x.time)
    for i, e in enumerate(events):
        end = events[i + 1].time if i + 1 < len(events) else span
        if pos < e.time:
            rest(pos, e.time)
        if e.tuplet:
            entries.append(e)
            pos = e.time + e.length
        else:
            length = min(e.length, end - e.time)
            assert length > 0, (staff, bar, e)
            for t, d in partition(length, e.time, False):
                entries.append(Entry(t, d, e.keys, e.velocity, e.art, t > e.time, t + d < e.time + length))
            pos = e.time + length
    if not entries:
        return []
    rest(pos, span)
    assert sum(e.length for e in entries) == span, (staff, bar, entries)
    beamed = []
    slurring = False

    def close_beam():
        if len(beamed) > 1:
            for n in beamed:
                n.beam = "continue"
            beamed[0].beam = "begin"
            beamed[-1].beam = "end"
        beamed.clear()

    for j, e in enumerate(entries):
        following = entries[j + 1] if j + 1 < len(entries) else None
        connected = "~" in e.art and following is not None and bool(following.keys)
        if slurring and not connected:
            e.slur = "stop"
            slurring = False
        elif not slurring and connected:
            e.slur = "start"
            slurring = True
        if e.tuplet:
            boundary = e.tuplet[2] == 0
        elif span in {5 * U, 7 * U}:
            boundary = e.time in {0, 3 * U, 5 * U}
        else:
            boundary = e.time % (2 * U) == 0
        flag = e.length <= U and e.keys
        if boundary or not flag:
            close_beam()
        if flag:
            beamed.append(e)
    close_beam()
    return entries


def tag(parent, name, value=None, **attrs):
    child = ET.SubElement(parent, name, {k.replace("_", "-"): str(v) for k, v in attrs.items()})
    if value is not None:
        child.text = str(value)
    return child


def dynamic(velocity):
    return ["pp", "p", "mp", "mf", "f", "ff", "fff"][bisect_right([49, 61, 72, 86, 100, 113], velocity)]


def write_note(measure, e, bar, accidentals, key_signature):
    display = e.length
    if e.tuplet:
        count, normal, index = e.tuplet
        display = e.length * count // normal
    kind, dots = TYPES[display]
    for j, key in enumerate(e.keys or (None,)):
        n = tag(measure, "note")
        if j:
            tag(n, "chord")
        if key is None:
            tag(n, "rest")
        else:
            p = tag(n, "pitch")
            letter, alter, octave = spell(key, bar)
            tag(p, "step", letter)
            if alter:
                tag(p, "alter", alter)
            tag(p, "octave", octave)
        tag(n, "duration", e.length)
        ties = [s for s, active in [("stop", e.tie_in), ("start", e.tie_out)] if active]
        for tie in ties:
            tag(n, "tie", type=tie)
        tag(n, "type", kind)
        for _ in range(dots):
            tag(n, "dot")
        if key is not None:
            current = accidentals.get((letter, octave), key_signature.get(letter, 0))
            if alter != current and not e.tie_in:
                tag(n, "accidental", {-1: "flat", 0: "natural", 1: "sharp"}[alter])
            accidentals[(letter, octave)] = alter
        if e.tuplet:
            change = tag(n, "time-modification")
            tag(change, "actual-notes", count)
            tag(change, "normal-notes", normal)
        if not j and e.beam:
            tag(n, "beam", e.beam, number=1)
        markings = tag(n, "notations")
        for tie in ties:
            tag(markings, "tied", type=tie)
        if not j:
            if e.slur:
                tag(markings, "slur", type=e.slur, number=1)
            if e.tuplet and index in {0, count - 1}:
                tag(markings, "tuplet", type="start" if index == 0 else "stop", number=1)
            if e.art == "roll":
                tag(tag(markings, "ornaments"), "tremolo", 3, type="single")
            elif not e.tie_in:
                signs = [
                    s
                    for sym, s in [(".", "staccato"), ("!", "strong-accent"), (">", "accent")]
                    if sym in e.art
                ]
                if signs:
                    accent = tag(markings, "articulations")
                    for sign in signs:
                        tag(accent, sign)
            if bar == 145 and e.time == 0:
                tag(markings, "fermata")
        if not len(markings):
            n.remove(markings)


def xml_score(parts, first=1, last=145, *, full=True, only=None):
    """The interchange file keeps every part. The printed systems omit tacet staves."""
    root = ET.Element("score-partwise", version="4.0")
    tag(tag(root, "work"), "work-title", TITLE)
    tag(root, "movement-title", TITLE)
    part_list = tag(root, "part-list")
    roster = []
    for group_no, section in enumerate(GROUPS, 1):
        chosen = [
            row
            for row in section
            if (not only or row[0] in only) and (full or any(first <= b <= last for b in parts[row[0]]))
        ]
        if len(chosen) > 1:
            group = tag(part_list, "part-group", type="start", number=group_no)
            tag(group, "group-symbol", "brace" if section[0][0] == "harp_r" else "bracket")
            tag(group, "group-barline", "yes" if section[0][0] != "S" else "no")
        for code, long, short, clef in chosen:
            roster.append((code, clef))
            p = tag(part_list, "score-part", id="P_" + code)
            tag(p, "part-name", long if full else short)
            tag(p, "part-abbreviation", short)
        if len(chosen) > 1:
            tag(part_list, "part-group", type="stop", number=group_no)
    for row, (staff, clef) in enumerate(roster):
        p = tag(root, "part", id="P_" + staff)
        previous_key = None
        previous_meter = None
        previous_dynamic = None
        last_played = 0
        for bar in range(first, last + 1):
            m = tag(p, "measure", number=bar)
            meter = bell.meters[bar - 1]
            key = KEYS[max(x for x in KEYS if x <= bar)]
            if bar == first or meter != previous_meter or key != previous_key:
                attributes = tag(m, "attributes")
                if bar == first:
                    tag(attributes, "divisions", 2 * U)
                if key != previous_key:
                    tag(tag(attributes, "key"), "fifths", key)
                if meter != previous_meter:
                    time = tag(attributes, "time")
                    num, den = meter.split("/")
                    tag(time, "beats", num)
                    tag(time, "beat-type", den)
                if bar == first:
                    c = tag(attributes, "clef")
                    tag(c, "sign", clef[0])
                    tag(c, "line", {"G": 2, "F": 4, "C": 3}[clef[0]])
                    if clef.endswith("8"):
                        tag(c, "clef-octave-change", -1)
                previous_meter, previous_key = meter, key
            if row == 0 and full and bar in bell.sections:
                direction = tag(m, "direction", placement="above")
                tag(tag(direction, "direction-type"), "rehearsal", bell.sections[bar])
            if row == 0 and full and (bar == first or (bar - 1) % 4 == 0 or bar in {60, 120, 140, 144}):
                direction = tag(m, "direction", placement="above")
                mark = tag(tag(direction, "direction-type"), "metronome")
                tag(mark, "beat-unit", "quarter")
                tag(mark, "per-minute", bell.bpm[bar - 1])
                tag(direction, "sound", tempo=bell.bpm[bar - 1])
            notes = notate(staff, bar, parts[staff].get(bar, []))
            if not notes:
                n = tag(m, "note")
                tag(n, "rest", measure="yes")
                tag(n, "duration", bell.lengths[bar - 1] * U)
            signature = {
                step: 1 if key > 0 else -1 for step in ("FCGDAEB" if key > 0 else "BEADGCF")[: abs(key)]
            }
            accidentals = {}
            seen = False
            for event in notes:
                if event.keys and not seen:
                    level = dynamic(event.velocity)
                    if bar - last_played >= 3 or previous_dynamic != level:
                        direction = tag(m, "direction", placement="below")
                        tag(tag(tag(direction, "direction-type"), "dynamics"), level)
                        previous_dynamic = level
                    seen = True
                    last_played = bar
                write_note(m, event, bar, accidentals, signature)
            if bar == 145 or bar % 12 == 0:
                tag(
                    tag(m, "barline", location="right"),
                    "bar-style",
                    "light-heavy" if bar == 145 else "light-light",
                )
    return root


def publish_xml(parts, path):
    score = xml_score(parts)
    ET.indent(score, space="  ")
    ET.ElementTree(score).write(path, encoding="utf-8", xml_declaration=True)
    print(path)


def engraving(parts, first, last, *, only=None, spacing=0.25, padding=10):
    """Use one unbroken, active-staff system per excerpt."""
    import verovio

    v = verovio.toolkit()
    v.setOptions(
        {
            "breaks": "none",
            "header": "none",
            "footer": "none",
            "adjustPageHeight": True,
            "pageWidth": 3900,
            "pageHeight": 9200,
            "spacingStaff": padding,
            "spacingBracketGroup": padding,
            "pageMarginTop": 25,
            "pageMarginBottom": 35,
            "pageMarginRight": 26,
            "pageMarginLeft": 26,
            "condense": "none",
            "spacingLinear": spacing,
            "spacingNonLinear": 0.59,
            "mnumInterval": 0,
            "scale": 40,
            "svgViewBox": True,
        }
    )
    score = xml_score(parts, first, last, full=False, only=only)
    if not v.loadData(ET.tostring(score, encoding="unicode")):
        raise ValueError(f"Unable to engrave bars {first}–{last}")
    svg = v.renderToSVG(1)
    if v.getPageCount() != 1 or svg.count('class="system"') != 1:
        raise ValueError(f"Bad system break for bars {first}–{last}")
    bounds = ET.fromstring(svg).attrib["viewBox"].split()
    return float(bounds[2]), float(bounds[3]), svg


# Three high-density passages turn the page every four bars instead of six.
# Give the returning clarinet and its answer a page of their own.
WIDTH, HEIGHT = 842, 1191
MARGIN = 49
ACTIVE = WIDTH - 2 * MARGIN
INK = "#132933"
COPPER = "#8F481F"
FAINT = "#9AA6A6"


def printed_system(parts, first, last):
    w, h, svg = engraving(parts, first, last, spacing=0.233)
    target = 1.317
    if h / w < target - 0.015:
        padding = min(24, round(10 + 19 * (target * w / h - 1)))
        w, h, svg = engraving(parts, first, last, spacing=0.233, padding=padding)
    elif h / w > target + 0.015:
        lo, hi = 0.233, 0.47
        for _ in range(4):
            sp = (lo + hi) * 0.5
            w, h, svg = engraving(parts, first, last, spacing=sp)
            if h / w > target:
                lo = sp
            else:
                hi = sp
    return svg


def layer(writer, canvas, svg, box):
    from pypdf import PdfReader, Transformation

    canvas.save()
    base = writer.add_page(PdfReader(io.BytesIO(canvas.getpdfdata())).pages[0])
    pdf = subprocess.run(["rsvg-convert", "-f", "pdf"], input=svg.encode(), capture_output=True, check=True)
    notation = PdfReader(io.BytesIO(pdf.stdout)).pages[0]
    w, h = float(notation.mediabox.width), float(notation.mediabox.height)
    x, y, width, height = box
    scale = min(width / w, height / h)
    transform = (
        Transformation().scale(scale).translate(x + (width - w * scale) / 2, y + (height - h * scale) / 2)
    )
    base.merge_transformed_page(notation, transform)
    base.compress_content_streams()


def label(c, x, y, content, font="Helvetica", size=12, colour=INK, align="left"):
    from reportlab.lib.colors import HexColor

    c.setFillColor(HexColor(colour))
    c.setFont(font, size)
    method = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
    method(x, y, content)


def rule(c, y, left=MARGIN, right=WIDTH - MARGIN, weight=0.55):
    from reportlab.lib.colors import HexColor

    c.setStrokeColor(HexColor(FAINT))
    c.setLineWidth(weight)
    c.line(left, y, right, y)


def stamp(seconds):
    m, s = divmod(round(seconds), 60)
    return f"{m}:{s:02}"


def quarter(c, x, y, bpm):
    from reportlab.lib.colors import HexColor

    c.saveState()
    c.setStrokeColor(HexColor(INK))
    c.setFillColor(HexColor(INK))
    c.setLineWidth(0.9)
    c.line(x + 3.45, y, x + 3.45, y + 12.8)
    c.translate(x, y)
    c.rotate(22)
    c.ellipse(-4, -2.62, 4, 2.62, fill=1, stroke=0)
    c.restoreState()
    label(c, x + 9, y - 1, "= " + str(bpm), "Helvetica", 12)


def new_sheet():
    from reportlab.pdfgen.canvas import Canvas

    return Canvas(io.BytesIO(), pagesize=(WIDTH, HEIGHT), pageCompression=1, invariant=1)


def cover(parts, writer, starts):
    from reportlab.lib.colors import HexColor

    c = new_sheet()
    right = WIDTH - MARGIN
    label(c, MARGIN, 1137, "CHIMERAX   /   ORCHESTRA", "Helvetica-Bold", 11, COPPER)
    label(c, right, 1137, "CONCERT PITCH     /     STUDY SCORE", "Helvetica", 11, INK, "right")
    rule(c, 1122)
    label(c, MARGIN, 1008, "The Thirteenth", "Times-Roman", 69)
    label(c, MARGIN + c.stringWidth("The Thirteenth ", "Times-Roman", 69), 1008, "Bell", "Times-Italic", 69)
    label(c, MARGIN + 2, 966, "A symphonic riddle in five continuous movements", "Times-Italic", 23)
    c.saveState()
    c.translate(704, 1028)
    c.rotate(-10)
    c.setStrokeColor(HexColor(COPPER))
    c.setLineWidth(0.53)
    c.ellipse(-8, 50, 8, 67)
    for i in range(45):
        t = i / 44
        r = 13 + 25 * (1 - (1 - min(1, t / 0.35)) ** 2) ** 0.5 + 25 * t**5
        y = 51 - 103 * t
        c.ellipse(-r, y - 0.18 * r, r, y + 0.18 * r)
    c.setFillColor(HexColor(COPPER))
    c.circle(7, -58, 7, fill=1, stroke=0)
    c.restoreState()
    label(c, MARGIN, 891, "THE QUESTION     /     CLARINET 1, BARS 1–4", "Helvetica-Bold", 11, COPPER)
    label(
        c,
        MARGIN,
        731,
        "The clarinet asks a twelve-note question. The glockenspiel repeats it an octave higher, one note",
        "Times-Roman",
        17,
    )
    label(
        c,
        MARGIN,
        707,
        "every twelve bars. Listen for the handpan and harp underneath each stroke. The last bell answers.",
        "Times-Roman",
        17,
    )
    rule(c, 675)
    label(c, MARGIN, 637, "Thirteen entrances", "Times-Roman", 26)
    pitch_names = [s.replace("b", " flat ")[:-1].strip() for s in bell.question]
    for i, (bar, name) in enumerate(bell.sections.items()):
        x = MARGIN + (389 if i >= 7 else 0)
        y = 572 - 29 * (i if i < 7 else i - 7)
        if i in (0, 7):
            for dx, heading in [(0, "BAR"), (40, "TIME"), (93, "PITCH"), (159, "CUE")]:
                label(c, x + dx, y + 29, heading, "Helvetica-Bold", 9, COPPER)
        label(c, x, y, str(bar), "Helvetica", 12)
        label(c, x + 40, y, stamp(starts[bar]), "Helvetica", 12)
        label(c, x + 93, y, pitch_names[i], "Times-Italic", 14)
        label(c, x + 159, y, name if bar != 145 else "XIII. The answer", "Times-Roman", 15)
        rule(c, y - 9, x, x + 353, 0.26)
    label(c, MARGIN, 330, "Orchestra", "Times-Roman", 25)
    for i, (role, text) in enumerate(
        [
            (
                "Strings",
                "Solo violin and cello, 10 first and 9 second violins, 6 inner strings, 8 cellos and 5 low strings.",
            ),
            ("Winds", "Two flutes, two clarinets, tenor saxophone and ocarina."),
            ("Brass", "Eight horns, four trumpets, four trombones and two tubas."),
            ("Percussion", "Two timpani parts, marimba, glockenspiel and handpan."),
            (
                "Voices and plucked strings",
                "Twelve wordless voices in four sections, concert harp and nylon-string guitar.",
            ),
        ]
    ):
        y = 296 - i * 24
        label(c, MARGIN, y, role, "Helvetica-Bold", 11)
        label(c, MARGIN + 165, y, text, "Times-Roman", 13.5)
    rule(c, 168)
    label(c, MARGIN, 139, "READING THE SCORE", "Helvetica-Bold", 10, COPPER)
    for j, line in enumerate(
        [
            "The page shows sounding pitches. Octave clefs keep the lower registers on the staff. Silent staves drop out.",
            "The inner and low strings use the cello model. Timpani rolls appear as tremolos and free harp flourishes use measured groups.",
            "Tempo marks give the opening pulse on each page. The MIDI performance includes rubato, individual attacks and expression.",
        ]
    ):
        label(c, MARGIN, 114 - j * 18, line, "Helvetica", 11)
    _, _, phrase = engraving(parts, 1, 4, only=["Cl1"], spacing=0.386)
    layer(writer, c, phrase, (MARGIN, 757, ACTIVE, 120))


def publish_pdf(parts, folder):
    from pypdf import PdfWriter

    plan = json.loads((folder / "timeline.json").read_text())
    starts = {b["bar"]: b["frame"] / plan["rate"] for b in plan["bars"]}
    if len(starts) != 145:
        raise ValueError("Engrave the full performance")
    writer = PdfWriter()
    writer.add_metadata({"/Title": TITLE + " | Concert-pitch study score", "/Subject": "ChimeraX Orchestra"})
    cover(parts, writer, starts)
    right = WIDTH - MARGIN
    pages = []
    for start in range(1, 145, 12):
        count = 4 if start in (49, 109, 133) else 6
        pages.extend((bar, bar + count - 1) for bar in range(start, start + 12, count))
    pages[-1] = (141, 145)
    for page, (first, last) in enumerate(pages, 1):
        section = 1 + (first - 1) // 12 * 12
        name = bell.sections[section] if first != 141 else "XIII. The answer"
        c = new_sheet()
        label(c, MARGIN, 1139, "THE THIRTEENTH BELL", "Helvetica-Bold", 11, COPPER)
        label(
            c,
            right,
            1139,
            f"BARS  {first}–{last}     /     {stamp(starts[first])}",
            "Helvetica",
            11,
            INK,
            "right",
        )
        label(c, MARGIN, 1094, name, "Times-Roman", 31)
        quarter(c, right - 51, 1096, bell.bpm[first - 1])
        rule(c, 1075)
        rule(c, 69)
        label(c, MARGIN, 45, "CHIMERAX ORCHESTRA     /     CONCERT PITCH", "Helvetica", 10)
        label(c, right, 45, str(page), "Helvetica-Bold", 11, INK, "right")
        svg = printed_system(parts, first, last)
        layer(writer, c, svg, (MARGIN - 3, 78, ACTIVE + 6, 988))
        if first == section or first == 141:
            writer.add_outline_item(title=name, page_number=page)
        print(f"Engraved bars {first}–{last}", flush=True)
    from pypdf.annotations import Link

    for i, bar in enumerate(bell.sections):
        target = next(j for j, (a, b) in enumerate(pages, 1) if a <= bar <= b)
        x = MARGIN + (389 if i >= 7 else 0)
        y = 572 - 29 * (i if i < 7 else i - 7)
        writer.add_annotation(
            page_number=0, annotation=Link(rect=(x, y - 8, x + 353, y + 19), target_page_index=target)
        )
    out = folder / "The-Thirteenth-Bell.pdf"
    writer.write(out)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "renders" / "bell" / "full")
    parser.add_argument("--xml-only", action="store_true")
    args = parser.parse_args()
    args.folder.mkdir(exist_ok=True, parents=True)
    parts = raw_parts()
    publish_xml(parts, args.folder / "The-Thirteenth-Bell.musicxml")
    if not args.xml_only:
        publish_pdf(parts, args.folder)


if __name__ == "__main__":
    main()
