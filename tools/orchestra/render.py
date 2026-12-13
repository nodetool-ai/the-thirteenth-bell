#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["pedalboard==0.9.26", "numpy>=2", "soundfile>=0.13", "mido>=1.3"]
# ///
"""Render orchestral scores through separate instances of the CHIMERAX VST3."""

import argparse
import json
import runpy
import time
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

import mido
import numpy as np
import pedalboard as pb
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "build/Chimerax_artefacts/Release/VST3/CHIMERAX.vst3"
RATE = 48000
PPQ = 960
TAIL = 3 * RATE
BLOCK = 1024
RING_OUT = 6 * RATE

# Factory program, initial trim in dB, seat (-1 left to +1 right), test pitch.
DESKS = {
    "nylon": ("Nylon Acoustic Guitar", -3, -0.36, 57),
    "harp": ("Concert Harp", -4, -0.65, 65),
    "violin": ("Solo Violin", 0, -0.45, 72),
    "cello": ("Solo Cello", 0, 0.35, 50),
    "trumpet": ("Solo Trumpet", -8, 0.26, 67),
    "horn": ("French Horn", -3, -0.3, 55),
    "trombone": ("Orchestral Trombone", -8, 0.42, 48),
    "clarinet": ("Warm Clarinet", -6, -0.15, 62),
    "sax": ("Tenor Saxophone", -6, 0.18, 57),
    "flute": ("Concert Wood Flute", -3, -0.24, 74),
    "marimba": ("Concert Marimba", -4, 0.58, 60),
    "glock": ("Glockenspiel & Bells", -9, 0.68, 86),
    "timpani": ("Taiko & Timpani", -2, -0.09, 38),
    "choir": ("Choir Vocal Tract", -7, 0, 62),
    "hang": ("Handpan / Hang Drum", -4, 0.39, 57),
    "ocarina": ("Terracotta Ocarina", -5, 0.08, 74),
    "tuba": ("Orchestral Tuba", -2, 0.14, 36),
}


def probe():
    return {
        "title": "Soundcheck",
        "bpm": [60, 60],
        "sections": {1: "Tuning"},
        "notes": [
            (name, i, 0, 2.4, desk[3] + shift, 84)
            for name, desk in DESKS.items()
            for i, shift in [(1, 0), (2, 5)]
        ],
    }


def roster(score):
    return score.get("players", {name: name for name in DESKS})


def arrange(score, start, end, parts):
    """Compile the conductor and all parts onto one integer tick and sample clock."""
    players = roster(score)
    meters = score.get("meters", [score.get("meter", "6/8")] * len(score["bpm"]))
    bar_ticks = [0]
    for meter in meters:
        beats, denom = map(int, meter.split("/"))
        bar_ticks.append(bar_ticks[-1] + beats * PPQ * 4 // denom)
    origin = bar_ticks[start - 1]
    length = bar_ticks[end] - origin
    bars, pulses = [], []
    # Integrate tempo in integer microseconds * PPQ. Only round once, at the
    # absolute timestamp. Ritardandi and metre changes share this same map in MIDI.
    elapsed = 0
    for i in range(start - 1, end):
        meter = meters[i]
        tick = bar_ticks[i] - origin
        span = bar_ticks[i + 1] - bar_ticks[i]
        # The earlier 6/8 score counts dotted quarters. Explicit pulses always use quarter BPM.
        rate = score["bpm"][i] * (1.5 if meter == "6/8" else 1)
        tempi = score.get("pulses", {}).get(i + 1, [rate])
        if not tempi or span % len(tempi) or min(tempi) <= 0:
            raise ValueError(f"Bad tempo subdivision in bar {i + 1}")
        bars.append(
            {
                "bar": i + 1,
                "tick": tick,
                "meter": meter,
                "ticks": span,
                "tempo_us": round(60_000_000 / tempi[0]),
                "section": score.get("sections", {}).get(i + 1),
            }
        )
        step = span // len(tempi)
        for tempo in tempi:
            us = round(60_000_000 / tempo)
            pulses.append((tick, elapsed, us))
            elapsed += us * step
            tick += step
    starts = [p[0] for p in pulses]

    def frame(tick):
        pos, origin_us, us = pulses[bisect_right(starts, tick) - 1]
        return round((origin_us + (tick - pos) * us) * RATE / (PPQ * 1_000_000))

    for bar in bars:
        bar["frame"] = frame(bar["tick"])

    def ride_frames(ride):
        if not ride:
            return []
        x, y = zip(*ride)
        if any(b <= a for a, b in pairwise(x)):
            raise ValueError(f"Unordered fader points: {ride}")
        points = []
        for bar in sorted(set(range(start, end + 2)).union(x)):
            if start <= bar <= end + 1:
                tick = round(np.interp(bar - 1, range(len(bar_ticks)), bar_ticks)) - origin
                points.append((frame(tick), float(np.interp(bar, x, y))))
        return points

    def envelope_frames(points):
        """Trim a freehand gain curve in absolute eighths to a preview."""
        if not points:
            return []
        x, y = zip(*points)
        ticks = np.rint(np.asarray(x) * PPQ / 2).astype(int) - origin
        if np.any(np.diff(ticks) <= 0):
            raise ValueError("Envelope points must be in time order")
        times = [0, *(int(t) for t in ticks if 0 < t < length), length]
        return [(frame(t), float(v)) for t, v in zip(times, np.interp(times, ticks, y))]

    tracks = {}
    seat_ids = {name: i for i, name in enumerate(players)}
    for name in parts:
        program, gain, pan, _ = DESKS[players[name]]
        settings = score.get("mix", {}).get(name, {})
        cc11 = []
        for eighth, value in score.get("cc11", {}).get(name, []):
            tick = round(eighth * PPQ / 2) - origin
            if tick >= length:
                break
            if tick <= 0:
                cc11 = [(0, 0, value)]
            elif not cc11 or cc11[-1][2] != value:
                cc11.append((tick, frame(tick), value))
        tracks[name] = {
            "instrument": players[name],
            "seat": seat_ids[name],
            "program": program,
            "eq": settings.get("eq", []),
            "gain_db": settings.get("gain", gain),
            "ride_db": ride_frames(settings.get("ride", [])),
            "envelope_db": envelope_frames(settings.get("envelope", [])),
            "pan": settings.get("pan", pan),
            "params": settings.get("params", {}),
            "cc11": cc11,
            "notes": [],
        }
    for name, bar, pos, dur, midi, vel in score["notes"]:
        if name not in players or not (
            1 <= bar <= len(score["bpm"])
            and 0 <= pos < (bar_ticks[bar] - bar_ticks[bar - 1]) * 2 / PPQ
            and 0 < dur
            and 0 <= midi <= 127
            and 1 <= vel <= 127
        ):
            raise ValueError(f"Bad note: {name} {bar} {pos} {dur} {midi} {vel}")
        if name not in tracks:
            continue
        onset = bar_ticks[bar - 1] - origin + round(pos * PPQ / 2)
        release = onset + round(dur * PPQ / 2)
        if release <= 0 or onset >= length:
            continue
        a, b = max(0, onset), min(length, release)
        tracks[name]["notes"].append(
            {
                "tick": a,
                "off_tick": b,
                "frame": frame(a),
                "off_frame": frame(b),
                "midi": midi,
                "velocity": vel,
            }
        )
    for name, part in tracks.items():
        last = {}
        part["notes"].sort(key=lambda n: (n["tick"], n["midi"]))
        for note in part["notes"]:
            if last.get(note["midi"], -1) > note["tick"] or note["tick"] >= note["off_tick"]:
                raise ValueError(f"{name} overlapping or empty note at {note}")
            last[note["midi"]] = note["off_tick"]
        # Set the dynamic before a held note is retriggered in a preview.
        if part["notes"]:
            first, final = part["notes"][0]["tick"], max(n["off_tick"] for n in part["notes"])
            cc = part["cc11"]
            before = [val for t, f, val in cc if t <= first]
            part["cc11"] = ([(first, frame(first), before[-1])] if before else []) + [
                e for e in cc if first < e[0] < final
            ]
        else:
            part["cc11"] = []
    return {
        "title": score["title"],
        "rate": RATE,
        "frames": frame(length) + round(score.get("tail", TAIL / RATE) * RATE),
        "meter": bars[0]["meter"],
        "tempos": [(t, us) for t, _, us in pulses],
        "room": score.get("room", {}),
        "ensemble_db": ride_frames(score.get("dynamics", [])),
        "stem_format": score.get("stem_format", "wav"),
        "ppq": PPQ,
        "bars": bars,
        "tracks": tracks,
    }


def events(part, unit):
    for tick, sample, value in part["cc11"]:
        yield tick if unit == "tick" else sample, bytes([176, 11, value])
    for n in part["notes"]:
        yield n[unit], bytes([144, n["midi"], n["velocity"]])
        yield n["off_" + unit], bytes([128, n["midi"], 0])


def ordered_events(part, unit):
    # At the same instant, release the previous note and change expression before the attack.
    order = {128: 0, 176: 1, 144: 2}
    return sorted(events(part, unit), key=lambda event: (event[0], order[event[1][0]]))


def write_midi(plan, file):
    midi = mido.MidiFile(ticks_per_beat=PPQ)
    conductor = midi.add_track(plan["title"])
    changes = []
    meter = None
    for bar in plan["bars"]:
        if meter != bar["meter"]:
            meter = bar["meter"]
            num, den = map(int, meter.split("/"))
            changes.append(
                (
                    bar["tick"],
                    mido.MetaMessage(
                        "time_signature",
                        numerator=num,
                        denominator=den,
                        clocks_per_click=36 if meter == "6/8" else 24,
                    ),
                )
            )
        if bar["section"]:
            changes.append((bar["tick"], mido.MetaMessage("marker", text=bar["section"])))
    changes.extend((tick, mido.MetaMessage("set_tempo", tempo=tempo)) for tick, tempo in plan["tempos"])
    last = 0
    for tick, msg in sorted(changes, key=lambda event: event[0]):
        conductor.append(msg.copy(time=tick - last))
        last = tick
    final_bar = plan["bars"][-1]
    end = final_bar["tick"] + final_bar["ticks"]
    conductor.append(mido.MetaMessage("end_of_track", time=end - last))
    for name, part in plan["tracks"].items():
        track = midi.add_track(part["program"] if name == part["instrument"] else name)
        port, channel = divmod(part["seat"], 16)
        track.append(mido.MetaMessage("midi_port", port=port))
        last = 0
        for tick, raw in ordered_events(part, "tick"):
            track.append(mido.Message.from_bytes(raw).copy(channel=channel, time=tick - last))
            last = tick
    midi.save(file)


def render_part(job):
    vst, name, part, frames, path, key = job
    plugin = pb.load_plugin(str(vst))
    plugin.program = part["program"]
    for param, value in part["params"].items():
        if param not in plugin.parameters:
            raise ValueError(f"{name}: unknown VST parameter {param}")
        setattr(plugin, param, value)
    # Skip long rests at either end while keeping the original block boundaries.
    sequence = ordered_events(part, "frame")
    start = max(0, sequence[0][0] // BLOCK - 4) * BLOCK
    stop = min(frames, sequence[-1][0] + RING_OUT)
    messages = [(raw, (offset - start) / RATE) for offset, raw in sequence]
    span = stop - start
    audio = plugin(messages, (span + 0.25) / RATE, RATE, num_channels=2, buffer_size=BLOCK)
    if str(plugin.program) != part["program"] or audio.shape[1] < span:
        raise RuntimeError(f"{name}: wrong program or short render")
    audio = audio[:, :span]
    if not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-6:
        raise RuntimeError(f"{name}: invalid or silent audio")
    temp = path.with_suffix(".tmp" + path.suffix)
    audio[:, -BLOCK:] *= np.linspace(1, 0, BLOCK)
    subtype = "FLOAT" if path.suffix == ".wav" else "PCM_24"
    if subtype == "PCM_24" and np.max(np.abs(audio)) >= 1:
        raise ValueError(f"{name}: reduce VST output gain before FLAC export")
    sf.write(temp, np.pad(audio.T, ((start, frames - stop), (0, 0))), RATE, subtype=subtype)
    temp.replace(path)
    path.with_suffix(".sha256").write_text(key)
    return name


def bounce(plan, folder, vst, jobs, force):
    stems = folder / "stems"
    stems.mkdir(parents=True, exist_ok=True)
    # Include the VST binary and host settings, exclude mix-only changes.
    bundle = sha256()
    for file in sorted(vst.rglob("*")) if vst.is_dir() else [vst]:
        if file.is_file():
            bundle.update(file.read_bytes())
    digest = bundle.hexdigest()
    pending = []
    active = {}
    for name, part in plan["tracks"].items():
        if not part["notes"]:
            continue
        path = stems / f"{name}.{plan['stem_format']}"
        active[name] = path
        signature = [
            digest,
            pb.__version__,
            RATE,
            plan["frames"],
            plan["stem_format"],
            part["program"],
            part["params"],
            part["notes"],
            BLOCK,
            RING_OUT,
        ]
        if part["cc11"]:
            signature.append(part["cc11"])
        key = sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        stamp = path.with_suffix(".sha256")
        if force or not path.exists() or not stamp.exists() or stamp.read_text() != key:
            pending.append((vst, name, part, plan["frames"], path, key))
    if not active:
        raise ValueError("No notes in this selection")
    print(f"{len(active) - len(pending)} cached, rendering", *(j[1] for j in pending), flush=True)
    if pending:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(render_part, pending))
    # Keep a reused preview folder in sync with the current selection.
    for path in stems.glob("*." + plan["stem_format"]):
        if path.stem in active:
            continue
        stamp = path.with_suffix(".sha256")
        if stamp.exists():
            path.unlink(missing_ok=True)
            stamp.unlink()
    return active


def db(x):
    return 20 * np.log10(max(1e-9, x))


def ride_gain(audio, points):
    if not points:
        return
    x, y = zip(*points)
    for a, b, lo, hi in zip(x, x[1:], y, y[1:]):
        if not lo and not hi:
            continue
        if lo == hi:
            audio[a:b] *= 10 ** (lo / 20)
        else:
            audio[a:b] *= np.linspace(
                10 ** (lo / 20), 10 ** (hi / 20), b - a, endpoint=False, dtype=np.float32
            )[:, None]
    audio[x[-1] :] *= 10 ** (y[-1] / 20)


def equalize(audio, bands):
    for frequency, gain, q in bands:
        audio = pb.PeakFilter(cutoff_frequency_hz=frequency, gain_db=gain, q=q)(audio.T, RATE).T
    return audio


def mix(plan, active, folder):
    bus = np.zeros((plan["frames"], 2), dtype=np.float32)
    print("               notes   peak  loud RMS (dBFS, before trim)")
    for name, path in active.items():
        part = plan["tracks"][name]
        audio, rate = sf.read(path, dtype="float32")
        if rate != RATE or audio.shape != bus.shape:
            raise ValueError(f"Invalid stem {path}, use --force")
        blocks = audio[: len(audio) // 4800 * 4800].reshape(-1, 9600)
        rms = np.sqrt(np.mean(blocks**2, axis=1))
        print(
            f"{name:14} {len(part['notes']):5} {db(abs(audio).max()):6.1f} "
            f"{db(np.percentile(rms[rms > rms.max() * 0.08], 85)):6.1f}"
        )
        pan = part["pan"]
        audio = equalize(audio, part["eq"])
        ride_gain(audio, part["ride_db"])
        ride_gain(audio, part["envelope_db"])
        audio *= np.sqrt([1 - pan, 1 + pan]) * 10 ** (part["gain_db"] / 20)
        bus += audio
    room = plan["room"]
    ride_gain(bus, plan["ensemble_db"])
    hall = pb.Reverb(
        room_size=room.get("size", 0.74),
        damping=room.get("damping", 0.56),
        dry_level=0,
        wet_level=room.get("wet", 0.13),
        width=1,
    )
    delay = round(room.get("predelay", 0) * RATE)
    wet = hall(bus.T, RATE).T
    if room.get("highpass"):
        wet = pb.HighpassFilter(cutoff_frequency_hz=room["highpass"])(wet.T, RATE).T
    bus[delay:] += wet[: len(bus) - delay]
    del wet
    if room.get("reflections"):
        # Opposite walls. Reflect a band-limited copy, never the feedback
        # of a previous tap. The two sides of the hall are asymmetric.
        early = pb.LowpassFilter(cutoff_frequency_hz=5700)(bus.T, RATE).T
        early = pb.HighpassFilter(cutoff_frequency_hz=170)(early.T, RATE).T
        for i, (seconds, level) in enumerate(room["reflections"]):
            frames = round(seconds * RATE)
            if 0 < frames < len(bus):
                bus[frames:, i % 2] += early[:-frames, 1 - i % 2] * level
        del early
    bus = equalize(bus, room.get("eq", []))
    if room.get("compression"):
        bus = pb.Compressor(**room["compression"])(bus.T, RATE).T
    bus[-RATE:] *= np.linspace(1, 0, RATE)[:, None]
    peak = np.max(abs(bus))
    if not np.isfinite(peak) or peak == 0:
        raise ValueError("Invalid mix")
    plan["master_gain_db"] = float(-1.5 - db(peak))
    bus *= 10 ** (plan["master_gain_db"] / 20)
    sf.write(folder / "mix.wav", bus, RATE, subtype="PCM_24")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, default=Path(__file__).with_name("bell.py"))
    parser.add_argument("--plugin", type=Path, default=PLUGIN)
    parser.add_argument("--bars", metavar="FIRST:LAST", help="inclusive, one-based")
    parser.add_argument("--solo", nargs="+", help="instrument families or individual player names")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--probe", action="store_true", help="two test notes per preset")
    parser.add_argument("--force", action="store_true", help="ignore cached audio")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    t = time.monotonic()
    score = probe() if args.probe else runpy.run_path(str(args.score))["score"]
    first, last = 1, len(score["bpm"])
    if args.bars:
        first, last = map(int, args.bars.split(":"))
        if not 1 <= first <= last <= len(score["bpm"]):
            parser.error("Invalid bar range")
    if not args.plugin.exists():
        parser.error(f"Build Chimerax_VST3 first or supply --plugin ({args.plugin} missing)")
    mode = "probe" if args.probe else "preview" if args.bars or args.solo else "full"
    folder = args.out or ROOT / "renders" / score.get("folder", "orchestra") / mode
    players = roster(score)
    if args.solo:
        unknown = set(args.solo) - set(players) - set(players.values())
        if unknown:
            parser.error(f"Unknown parts: {sorted(unknown)}")
    parts = [p for p, kind in players.items() if not args.solo or p in args.solo or kind in args.solo]
    plan = arrange(score, first, last, parts)
    active = bounce(plan, folder, args.plugin.resolve(), args.jobs, args.force)
    mix(plan, active, folder)
    write_midi(plan, folder / "score.mid")
    (folder / "timeline.json").write_text(json.dumps(plan, indent=2) + "\n")
    print(f"{plan['frames'] / RATE:.2f}s of music in {time.monotonic() - t:.2f}s: {folder / 'mix.wav'}")


if __name__ == "__main__":
    main()
