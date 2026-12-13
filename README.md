# The Thirteenth Bell

**[Listen and follow the score](https://nodetool-ai.github.io/the-thirteenth-bell/)** · [PDF](docs/The-Thirteenth-Bell.pdf) · [MusicXML](docs/The-Thirteenth-Bell.musicxml) · [MIDI](docs/score.mid) · [MP3](docs/audio/The-Thirteenth-Bell.mp3)

A clarinet plays twelve notes. The glockenspiel repeats the phrase an octave higher, one stroke every twelve bars. The last note of the piece supplies the answer.

*The Thirteenth Bell* is a five-movement work for 83 orchestral parts. The performance lasts 5 minutes 25 seconds. Each of the 83 rings on the bell lights up with its own part.

## Reading along

**Main lines** follows the melodies and their counterpoint as they pass between sections. **Full orchestra** shows every active staff in the current system. Both views use the same recording. The score turns automatically and the cursor follows the changing pulse.

- Click a note to play from its onset. Click a bar number to begin at its downbeat.
- Use the arrows beside the bar range to move by system. Use the left and right arrow keys on the score to move by bar.
- Expand the score to make more room, then choose a zoom level. Escape restores the page.
- Below the score, compare the isolated clarinet phrase with the thirteen bell strokes gathered into a single phrase. Select a note there to hear it in the orchestra.

| Time | Bars | Listen for |
| --- | --- | --- |
| 0:00 | 1–24 | A clarinet alone with a bell, then an arching second melody in the solo violin |
| 1:10 | 25–60 | Two clarinets and eight cellos chasing one another in seven |
| 2:03 | 61–84 | Tenor saxophone and solo cello handing a phrase back and forth, then four vocal lines |
| 3:12 | 85–108 | A waltz that loses an eighth note from each of its last two bars |
| 3:40 | 109–145 | A dance in five, the two themes together, then a return to the opening question |

## The performance

The recording uses separate instances of the ChimeraX VST3 for 40 strings, 18 brass, 12 wordless voices, 6 winds and 7 plucked and percussion parts. The inner and low strings use the cello model in different registers. The [composition](tools/orchestra/bell.py) specifies the notes, orchestration, tempo curves, dynamics and individual players.

The study score reunites players on 34 staves, at concert pitch with octave clefs. It regularizes ornamental timing and writes timpani rolls as tremolos. The MIDI file preserves individual timing and expression on 83 tracks plus the conductor track. Assign separate instruments when importing it.

## Run locally

Open [docs/index.html](docs/index.html) with the rest of the `docs` folder alongside it. Playback needs no plugin, external service or build step. GitHub Pages serves this folder from the `main` branch.

To verify the score, MIDI and playback timeline without the plugin, install [uv](https://docs.astral.sh/uv/) and run the tests from the repository root.

```sh
uv run tools/orchestra/test_render.py
```

## Render a new take

Rendering requires a compatible ChimeraX VST3 installed separately. Set `VST` to its path. The Python scripts declare their own dependencies. The PDF export also uses `rsvg-convert` from librsvg, and the listening page export uses FFmpeg with libmp3lame.

```sh
VST="/path/to/CHIMERAX.vst3"

# Preview four bars with just two clarinets and marimba.
uv run tools/orchestra/render.py --plugin "$VST" --bars 25:28 --solo Cl1 Cl2 marimba

# Render the full work and regenerate the listening edition.
uv run tools/orchestra/render.py --plugin "$VST" --jobs 8
uv run tools/orchestra/study.py
uv run tools/orchestra/listen.py --site docs
```

The [renderer](tools/orchestra/render.py) caches unchanged stems. Previews go to `renders/bell/preview`. The full take, 48 kHz 24-bit master, timeline, stems and standalone listening page go to `renders/bell/full`. These local intermediates stay out of version control.

Edit [listen.html](tools/orchestra/listen.html) to change the player. [study.py](tools/orchestra/study.py) creates the MusicXML and print edition. [follow.py](tools/orchestra/follow.py) links the [Verovio](https://www.verovio.org/) engraving to the same tempo map used by the renderer. The site in [docs](docs/) contains the finished audio, score and player.
