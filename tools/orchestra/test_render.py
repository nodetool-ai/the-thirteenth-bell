# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["pedalboard==0.9.26", "numpy>=2", "soundfile>=0.13", "mido>=1.3", "verovio==6.4.1"]
# ///
"""Verify the composition, conductor, MIDI, engraving and player timing."""

import runpy
import tempfile
import unittest
from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import mido
import render


class ScoreTests(unittest.TestCase):
    def test_tied_note_and_tempo_change(self):
        score = {
            "title": "test",
            "bpm": [60, 120, 60],
            "notes": [("cello", 1, 3, 5, 50, 80), ("cello", 2, 2, 7, 50, 72)],
        }
        plan = render.arrange(score, 2, 3, ["cello"])
        self.assertEqual(plan["frames"], 3 * render.RATE + render.TAIL)
        a, b = plan["tracks"]["cello"]["notes"]
        self.assertEqual(a["frame"], 0)
        self.assertEqual(a["off_frame"], 16000)
        self.assertEqual(b["off_frame"], 96000)
        events = sorted(render.events(plan["tracks"]["cello"], "frame"))
        self.assertEqual([msg[0] for _, msg in events], [144, 128, 144, 128])

    def test_duplicate_note(self):
        with self.assertRaisesRegex(ValueError, "overlapping"):
            render.arrange(
                {"title": "test", "bpm": [60], "notes": [("flute", 1, 0, 3, 74, 80)] * 2}, 1, 1, ["flute"]
            )

    def test_bell(self):
        score = runpy.run_path(str(Path(__file__).with_name("bell.py")))["score"]
        players = render.roster(score)
        self.assertEqual(len(players), 83)
        self.assertEqual(set(players.values()), set(render.DESKS))
        plan = render.arrange(score, 1, 145, players)
        bells = plan["tracks"]["bell"]["notes"]
        reply = plan["tracks"]["Cl1"]["notes"][:12]
        self.assertEqual([n["midi"] - 12 for n in bells], [n["midi"] for n in reply] + [60])
        self.assertEqual(len(bells), 13)
        for chime, bar in zip(bells, plan["bars"][::12], strict=True):
            self.assertLess(abs(chime["frame"] - bar["frame"]), render.RATE * 0.01)
        self.assertEqual(len({b["meter"] for b in plan["bars"]}), 6)
        self.check_midi(score, (4, 4))

    def test_mixed_meter_and_expression_boundary(self):
        score = {
            "title": "test",
            "bpm": [120, 60],
            "meters": ["7/8", "3/4"],
            "pulses": {2: [60, 120, 60]},
            "notes": [("horn", 1, 6, 5, 58, 88), ("horn", 2, 4, 2, 60, 80)],
            "cc11": {"horn": [(5, 45), (8, 77), (11, 96)]},
        }
        full = render.arrange(score, 1, 2, ["horn"])
        clip = render.arrange(score, 2, 2, ["horn"])
        self.assertEqual(full["frames"] - clip["frames"], round(1.75 * render.RATE))
        self.assertEqual(clip["frames"], round(2.5 * render.RATE) + render.TAIL)
        part = clip["tracks"]["horn"]
        self.assertEqual(part["notes"][0]["off_frame"], round(1.5 * render.RATE))
        self.assertEqual(part["cc11"], [(0, 0, 45), (480, 24000, 77), (1920, 72000, 96)])
        self.assertEqual([m[0] for t, m in render.ordered_events(part, "tick") if t == 1920], [128, 176, 144])

    def test_listening_score(self):
        import re

        import bell
        import follow

        plan = render.arrange(bell.score, 1, 145, render.roster(bell.score))
        reading = follow.build(plan)
        ids = set(re.findall(r'id="([^"]+)"', reading["symbols"]))
        self.assertEqual(len(reading["systems"]), 36)
        for version in (0, 1):
            system = [pair[version] for pair in reading["systems"]]
            measures = [bar for item in system for bar in item["bars"]]
            self.assertEqual(len(measures), 145)
            for item in system:
                self.assertTrue(set(re.findall(r'href="#([^"]+)"', item["ink"])) <= ids)
                self.assertIn("data-t=", item["ink"])
            last = 0
            for measure, bar, beats in zip(measures, plan["bars"], reading["beats"], strict=True):
                left, right, path = measure
                self.assertEqual(path[0][0], last)
                self.assertEqual(beats[0], last)
                self.assertLessEqual(abs(path[0][0] / 1000 - bar["frame"] / render.RATE), 0.00052)
                self.assertTrue(left <= path[0][1] < path[-1][1] <= right)
                self.assertEqual(len(beats), int(bar["meter"].split("/")[0]))
                self.assertTrue(all(b[0] > a[0] and b[1] > a[1] for a, b in pairwise(path)))
                last = path[-1][0]

    def test_notation(self):
        # Re-read pitches as a musician would, from key signatures and printed
        # accidentals. Compare with the source desks, before orchestral doubling.
        import study

        bell = study.bell
        expected = defaultdict(Counter)
        for staff, notes in bell.parts.items():
            for onset, _, pitches, *_ in notes:
                bar = bisect_right(bell.starts, onset + 1e-6)
                counts = expected[staff, bar]
                if staff == "kettle" and bar in study.ROLLS:
                    counts[pitches[0]] = 1
                else:
                    counts.update(pitches)

        root = study.xml_score(study.raw_parts())
        self.assertEqual(len(root.findall("part")), 34)
        actual = defaultdict(Counter)
        for part in root.findall("part"):
            staff = part.get("id")[2:]
            if staff in ("harp_l", "harp_r"):
                staff = "harp"
            self.assertEqual(len(part.findall("measure")), 145)
            fifths = 0
            for measure in part.findall("measure"):
                bar = int(measure.get("number"))
                fifths = int(measure.findtext("attributes/key/fifths", str(fifths)))
                signature = ("BEADGCF" if fifths < 0 else "FCGDAEB")[: abs(fifths)]
                accidentals = {}
                elapsed = 0
                for note in measure.findall("note"):
                    if note.find("chord") is None:
                        elapsed += int(note.findtext("duration"))
                    pitch = note.find("pitch")
                    if pitch is None:
                        continue
                    step = pitch.findtext("step")
                    octave = int(pitch.findtext("octave"))
                    accidental = note.findtext("accidental")
                    if accidental:
                        accidentals[step, octave] = {"flat": -1, "sharp": 1, "natural": 0}[accidental]
                    default = (1 if fifths > 0 else -1) if step in signature else 0
                    alter = accidentals.get((step, octave), default)
                    self.assertEqual(alter, int(pitch.findtext("alter", "0")), (staff, bar))
                    if note.find("tie[@type='stop']") is None:
                        key = (octave + 1) * 12 + "C D EF G A B".index(step) + alter
                        actual[staff, bar][key] += 1
                self.assertEqual(elapsed, study.U * bell.lengths[bar - 1], (staff, bar))
        self.assertEqual(dict(actual), dict(expected))

    def test_clipped_faders(self):
        score = {
            "title": "test",
            "bpm": [60, 60],
            "meters": ["4/4", "4/4"],
            "notes": [("flute", 1, 6, 8, 77, 80)],
            "dynamics": [(1, -6), (2, -3), (2.5, 0), (3, -6)],
            "mix": {"flute": {"envelope": [(6, -8), (10, 0), (14, -6)]}},
        }
        plan = render.arrange(score, 2, 2, ["flute"])
        self.assertEqual(plan["ensemble_db"], [(0, -3), (96000, 0), (192000, -6)])
        self.assertEqual(
            plan["tracks"]["flute"]["envelope_db"], [(0, -4), (48000, 0), (144000, -6), (192000, -6)]
        )

    def check_midi(self, score, meter):
        plan = render.arrange(score, 1, len(score["bpm"]), render.roster(score))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "score.mid"
            render.write_midi(plan, path)
            midi = mido.MidiFile(path)
        self.assertEqual(len(midi.tracks), len(plan["tracks"]) + 1)
        self.assertEqual(
            sum(m.time for m in midi.tracks[0]), plan["bars"][-1]["tick"] + plan["bars"][-1]["ticks"]
        )
        signature = next(m for m in midi.tracks[0] if m.type == "time_signature")
        self.assertEqual((signature.numerator, signature.denominator), meter)
        self.assertEqual(len({t.name for t in midi.tracks}), len(midi.tracks))
        expected = []
        for part in plan["tracks"].values():
            self.assertTrue(part["notes"])
            expected.extend(render.events(part, "frame"))
        actual = []
        seconds = 0
        for message in midi:
            seconds += message.time
            if message.type in ("note_on", "note_off", "control_change"):
                actual.append((round(seconds * render.RATE), message.copy(channel=0).bin()))
        # MIDI seconds accumulate as floats. A half-sample can round either way.
        for (frame, raw), (observed, message) in zip(sorted(expected), sorted(actual), strict=True):
            self.assertLessEqual(abs(frame - observed), 1)
            self.assertEqual(raw, message)


if __name__ == "__main__":
    unittest.main()
