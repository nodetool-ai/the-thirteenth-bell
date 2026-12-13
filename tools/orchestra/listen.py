#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["pedalboard==0.9.26", "numpy>=2", "soundfile>=0.13", "mido>=1.3", "verovio==6.4.1"]
# ///
"""Publish The Thirteenth Bell as a standalone player and optional static site."""

import argparse
import base64
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import follow
import numpy as np
import pedalboard as pb
import soundfile as sf
from render import RATE, ROOT, ride_gain

MASTER = "The-Thirteenth-Bell.mp3"
LABELS = ["G", "E♭", "D", "A", "C", "B", "G", "B♭", "A♭", "E♭", "F", "G", "C"]


def encode(source, destination, title, chapters=()):
    # Use a seekable output so the gapless encoder delay is recorded.
    info = [";FFMETADATA1", f"title={title}", "album=ChimeraX Orchestra"]
    for first, last, name in chapters:
        info.extend(("[CHAPTER]", f"TIMEBASE=1/{RATE}", f"START={first}", f"END={last}", f"title={name}"))
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            source,
            "-f",
            "ffmetadata",
            "-i",
            "pipe:0",
            "-map",
            "0:a",
            "-map_metadata",
            "1",
            "-map_chapters",
            "1",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "0",
            "-id3v2_version",
            "3",
            destination,
        ],
        input=("\n".join(info) + "\n").encode(),
        check=True,
    )


def publish_mp3(plan, folder):
    entrances = [bar for bar in plan["bars"] if bar["section"]]
    if (
        plan["rate"] != RATE
        or len(entrances) != 13
        or len(plan["bars"]) != 145
        or plan["bars"][0]["bar"] != 1
    ):
        raise ValueError("Use the full 145-bar render of bell.py")
    mix = folder / "mix.wav"
    info = sf.info(mix)
    if info.frames != plan["frames"] or info.samplerate != RATE or info.channels != 2:
        raise ValueError("Master and timeline disagree")
    ends = [bar["frame"] for bar in entrances[1:]] + [plan["frames"]]
    chapters = [(b["frame"], end, b["section"]) for b, end in zip(entrances, ends, strict=True)]
    encode(mix, folder / MASTER, plan["title"], chapters)
    print(folder / MASTER)


def excerpts(plan, folder):
    """Use the VST recordings for both examples. No pitch shifting or time stretching."""
    clarinet = plan["tracks"]["Cl1"]
    glock = plan["tracks"]["bell"]
    theme = clarinet["notes"][:12]
    chimes = glock["notes"]
    target = [n["midi"] + 12 for n in theme] + [72]
    if [n["midi"] for n in chimes] != target:
        raise ValueError("The opening phrase or the glockenspiel part has changed")
    answer = plan["bars"][4]["frame"]
    stems = folder / "stems"
    reed, _ = sf.read(stems / "Cl1.flac", frames=answer + round(1.75 * RATE), dtype="float32")
    ride_gain(reed, [p for p in clarinet["envelope_db"] if p[0] < len(reed)])
    bells = np.zeros((answer + 4 * RATE, 2), dtype=np.float32)
    starts = [n["frame"] for n in theme] + [answer]
    with sf.SoundFile(stems / "bell.flac") as stem:
        for i, (start, note) in enumerate(zip(starts, chimes, strict=True)):
            # Every stroke retains its own attack. Damp the previous stroke
            # after the next one sounds. Leave the last C to die away.
            lead = min(512, note["frame"], start)
            stem.seek(note["frame"] - lead)
            gap = starts[i + 1] - start if i + 1 < len(starts) else len(bells) - start
            count = min(len(bells) - start, gap + round(1.4 * RATE))
            clip = stem.read(count + lead, dtype="float32")
            clip[lead + gap :] *= np.linspace(1, 0, count - gap)[:, None] ** 2
            bells[start - lead : start + count] += clip
    for audio, onsets in ((reed, starts[:-1]), (bells, starts)):
        hall = pb.Reverb(room_size=0.80, damping=0.54, wet_level=0.18, dry_level=0, width=1)
        audio += hall(audio.T, RATE).T
        audio[-RATE:] *= np.linspace(1, 0, RATE)[:, None]
        # Keep the examples near the level of the opening orchestral statement.
        audio *= min(0.70 / float(np.max(np.abs(audio))), 0.049 / float(np.sqrt(np.mean(audio**2))))
        yield audio, [round(n / RATE, 5) for n in onsets]


def waveform(audio):
    n = len(audio) // 512
    samples = audio[: n * 512].reshape(512, -1)
    strength = 0.6 * np.max(np.abs(samples), axis=1) + 1.6 * np.sqrt(np.mean(samples**2, axis=1))
    return np.rint(100 * (strength / strength.max()) ** 0.62).astype(int).tolist()


def publish_html(plan, folder, site=None):
    def event(note):
        return [round(1000 * note["frame"] / RATE), round(1000 * note["off_frame"] / RATE), note["velocity"]]

    def track(audio, starts, mp3):
        return {
            "length": len(audio) / RATE,
            "wave": waveform(audio),
            "starts": starts,
            "sound": mp3.read_bytes(),
        }

    bars = plan["bars"]
    chapters = [b for b in bars if b["section"]]
    orchestra = plan["tracks"]
    master, _ = sf.read(folder / "mix.wav", dtype="float32")
    tracks = [track(master, [b["frame"] / RATE for b in chapters], folder / MASTER)]
    del master
    with tempfile.TemporaryDirectory() as temp:
        wav, mp3 = Path(temp) / "example.wav", Path(temp) / "example.mp3"
        for (samples, onsets), title in zip(
            excerpts(plan, folder), ["Opening clarinet", "The bell melody"], strict=True
        ):
            sf.write(wav, samples, RATE, subtype="PCM_24")
            encode(wav, mp3, title)
            tracks.append(track(samples, onsets, mp3))

    data = {
        **follow.build(plan),
        "tracks": tracks,
        "pitches": LABELS,
        "chapters": [b["section"] for b in chapters],
        "bars": [[b["frame"] / RATE, b["meter"]] for b in bars],
        "parts": [[event(n) for n in part["notes"]] for part in orchestra.values()],
        "soloists": [orchestra[k]["seat"] for k in ("Cl1", "bell")],
    }
    template = Path(__file__).with_name("listen.html").read_text(encoding="utf-8")
    files = [t.pop("sound") for t in tracks]

    def serialize():
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    if site:
        (site / "audio").mkdir(exist_ok=True, parents=True)
        for t, name, contents in zip(tracks, [MASTER, "clarinet.mp3", "bells.mp3"], files, strict=True):
            t["url"] = "audio/" + name
            (site / t["url"]).write_bytes(contents)
        for name in ("The-Thirteenth-Bell.pdf", "The-Thirteenth-Bell.musicxml", "score.mid"):
            shutil.copyfile(folder / name, site / name)
        (site / ".nojekyll").touch()
        (site / "performance.js").write_text("const score=" + serialize() + ";\n", encoding="utf-8")
        page = template.replace("const score = /*SCORE_DATA*/;", "").replace(
            '<script>\n"use strict";', '<script src="performance.js"></script>\n<script>\n"use strict";'
        )
        if 'src="performance.js"' not in page:
            raise ValueError("Missing performance script")
        (site / "index.html").write_text(page, encoding="utf-8")
        print(site / "index.html")

    for t, contents in zip(tracks, files, strict=True):
        t.pop("url", None)
        t["sound"] = base64.b64encode(contents).decode("ascii")
    out = folder / "listen.html"
    out.write_text(template.replace("/*SCORE_DATA*/", serialize()), encoding="utf-8")
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "renders" / "bell" / "full")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mp3-only", action="store_true")
    mode.add_argument("--site", type=Path, help="also export static site here after running study.py")
    args = parser.parse_args()
    plan = json.loads((args.folder / "timeline.json").read_text())
    publish_mp3(plan, args.folder)
    if not args.mp3_only:
        publish_html(plan, args.folder, args.site)


if __name__ == "__main__":
    main()
