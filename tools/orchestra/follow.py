"""Connect the engraved study score to the conductor's clock, offline."""

import re
import xml.etree.ElementTree as ET
from bisect import bisect_right
from collections import defaultdict
from statistics import median

import study

# The small score follows the musical argument across desks. Each row is
# four bars, except the last which also includes the answer at bar 145.
FEATURED = {
    1: "Cl1 bell II solo_cello",
    5: "Fl1 harp_r concertmaster solo_cello",
    9: "Cl1 tenor I celli",
    13: "Cl1 bell I middle",
    17: "Fl1 H1 I celli",
    21: "Fl1 Cl1 marimba celli",
    25: "Fl1 Cl1 Cl2 bell",
    29: "Cl1 tenor I celli",
    33: "Fl2 Cl1 marimba I",
    37: "tenor dome bell guitar",
    41: "Fl1 Cl2 I celli",
    45: "Cl1 Tr1 I middle",
    49: "H1 H3 bell I",
    53: "H1 Tr1 I celli",
    57: "Fl2 Tr1 I celli",
    61: "tenor bell guitar solo_cello",
    65: "Cl2 tenor guitar solo_cello",
    69: "Cl1 H1 I solo_cello",
    73: "bell S A T B",
    77: "S A T B",
    81: "Fl1 clay Cl1 guitar",
    85: "Fl1 Cl1 bell concertmaster",
    89: "Fl1 tenor H1 I",
    93: "Fl2 Cl2 tenor I",
    97: "H1 bell I II",
    101: "Fl1 Cl1 Tr1 I",
    105: "Fl2 H1 I celli",
    109: "H1 Tr1 bell I",
    113: "Tr1 S I celli",
    117: "Cl1 H1 I celli",
    121: "Cl1 H1 bell concertmaster",
    125: "Cl1 H1 I celli",
    129: "Fl1 Tr1 S I",
    133: "Cl1 H1 bell I",
    137: "Tr1 harp_r S concertmaster",
    141: "Cl1 bell guitar solo_cello",
}

SVG = "{http://www.w3.org/2000/svg}"
LINK = "{http://www.w3.org/1999/xlink}href"
ET.register_namespace("", SVG[1:-1])


def clock(plan):
    """Match the renderer, including changes of tempo within a beat."""
    ppq = plan["ppq"]
    ticks, elapsed, tempi = [], [], []
    for tick, us in plan["tempos"]:
        elapsed.append(elapsed[-1] + (tick - ticks[-1]) * tempi[-1] if ticks else 0)
        ticks.append(tick)
        tempi.append(us)

    def seconds(tick):
        i = bisect_right(ticks, tick) - 1
        return (elapsed[i] + (tick - ticks[i]) * tempi[i]) / (ppq * 1_000_000)

    for b in plan["bars"]:
        if round(plan["rate"] * seconds(b["tick"])) != b["frame"]:
            raise ValueError(f"Tempo map disagrees with bar {b['bar']}")
    return seconds


def groups(node, name):
    return node.findall(f".//{SVG}g[@class='{name}']")


def unpack(node):
    return [int(x) for x in re.findall(r"-?\d+", node)]


def compact(node):
    """Trim SVG metadata and share Verovio's glyph outlines across systems."""
    for e in node.iter():
        e.attrib.pop("id", None)
        cls = e.attrib.pop("class", "")
        if "placeholder" in cls.split():
            e.clear()
            continue
        if cls in {"dynam", "label"}:
            e.set("class", cls)
        if LINK in e.attrib:
            e.set("href", e.attrib.pop(LINK).split("-")[0])
        if e.text and not e.text.strip():
            e.text = None
        e.tail = None
    return ET.tostring(node, encoding="unicode").replace(f' xmlns="{SVG[1:-1]}"', "")


def layout(parts, plan, seconds, glyphs, first, last, featured):
    only = FEATURED[first].split() if featured else None
    names = [
        row[0]
        for group in study.GROUPS
        for row in group
        if (only is None or row[0] in only) and any(first <= b <= last for b in parts[row[0]])
    ]
    if only and set(only) != set(names):
        raise ValueError(f"Silent selection at bar {first}")
    _, _, svg = study.engraving(parts, first, last, only=only, spacing=0.36 if only else 0.25, padding=8)
    root = ET.fromstring(svg)
    for symbol in root.find(SVG + "defs"):
        code = symbol.attrib["id"].split("-")[0]
        if code not in glyphs:
            glyphs[code] = compact(symbol).replace("<g>", f'<g id="{code}">', 1)

    page = groups(root, "page-margin")[0]
    _, _, w, h = unpack(root.find(SVG + "svg").attrib["viewBox"])
    dx, dy = unpack(page.attrib["transform"])
    system = groups(page, "system")[0]
    for e in groups(system, "measure"):
        for child in list(e):
            if child.get("class", "").startswith("mNum"):
                e.remove(child)
    bars = []
    units = plan["ppq"] // (2 * study.U)
    for b, m in zip(range(first, last + 1), groups(system, "measure"), strict=True):
        bar = plan["bars"][b - 1]
        origin = bar["tick"]
        end = origin + bar["ticks"]
        staves = groups(m, "staff")
        left, _, right, _ = unpack(staves[0].find(SVG + "path").attrib["d"])
        columns = defaultdict(list)
        for staff, name in zip(staves, names, strict=True):
            written = study.notate(name, b, parts[name].get(b, []))
            notes = [event for event in written for _ in event.keys]
            shapes = groups(staff, "note")
            if len(shapes) != len(notes):
                raise ValueError(f"Bar {b} {name} has {len(notes)} notes but {len(shapes)} glyphs")
            for shape, note in zip(shapes, notes, strict=True):
                glyph = groups(shape, "notehead")[0].find(SVG + "use")
                x = unpack(glyph.attrib["transform"])[0] + 108  # centre of a notehead
                at = origin + note.time * units
                off = at + note.length * units
                columns[at].append(x)
                shape.set("data-t", f"{round(seconds(at) * 1000)} {round(seconds(off) * 1000)}")
            # In a rest at the start of the bar the first note is not the downbeat.
            rests = groups(staff, "rest")
            pauses = [event for event in written if not event.keys]
            if len(rests) == len(pauses):
                for rest, pause in zip(rests, pauses, strict=True):
                    glyph = rest.find(".//" + SVG + "use")
                    if glyph is not None:
                        x = unpack(glyph.attrib["transform"])[0] + 108
                        columns[origin + pause.time * units].append(x)
        points = {tick: round(median(xs)) for tick, xs in sorted(columns.items())}
        points.setdefault(origin, left + min(1200 if b == first else 110, (right - left) // 2))
        points[end] = right - 28
        # The cursor follows the actual spacing of the notation, not a ruler.
        # Add each tempo boundary as well, so even a held chord breathes in time.
        anchors = sorted(points)
        path = []
        for tick in sorted(set(anchors) | {t for t, _ in plan["tempos"] if origin < t < end}):
            pos = points.get(tick)
            if pos is None:
                j = bisect_right(anchors, tick)
                a, z = anchors[j - 1], anchors[j]
                pos = round(points[a] + (points[z] - points[a]) * (tick - a) / (z - a))
            if path and pos <= path[-1][1]:
                raise ValueError(f"Overlapping time columns at bar {b}, tick {tick}")
            path.append([round(seconds(tick) * 1000), pos])
        bars.append([left, right, path])
    return {"box": [-dx, -dy, w, h], "bars": bars, "ink": compact(system)}


def build(plan):
    parts = study.raw_parts()
    seconds = clock(plan)
    glyphs = {}
    systems = []
    for start in range(1, 145, 4):
        end = start + (4 if start == 141 else 3)
        systems.append(
            [layout(parts, plan, seconds, glyphs, start, end, featured) for featured in (True, False)]
        )
    beats = []
    for bar in plan["bars"]:
        count, unit = map(int, bar["meter"].split("/"))
        beats.append([round(seconds(bar["tick"] + i * plan["ppq"] * 4 // unit) * 1000) for i in range(count)])
    return {"systems": systems, "symbols": "".join(glyphs.values()), "beats": beats}
