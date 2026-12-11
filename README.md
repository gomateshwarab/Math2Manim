# Math2Manim

Ask a question about a mathematical idea. Get back a Manim film.

```
"Why is a^2 + b^2 = c^2?"
      |
      v
 intent -> cartographer -> curriculum -> math -> storyboard -> composer
      |                                                         |
      |                       knowledge tree, acts,             v
      |                       equations, shot list         scene.py
      v                                                         |
 runs/<run-id>/  <-- every stage output is kept as JSON   static check + repair
                                                                |
                                                                v
                                                          manim -> MP4
```

[![Offline sample film](docs/showcase/offline-sample.gif)](docs/showcase/offline-sample.mp4)

*The offline sample: a fixed scene that the tests and rehearsals use. It needs no model and no API key.*

## How it works

Six model stages plan the film, each with its own charter in
[`src/mathfilm/agents/`](src/mathfilm/agents):

| # | Stage | What it writes |
|---|---|---|
| 1 | Intent | The one claim the viewer must believe at the end, the audience and the "big zoom" moment (`01_intent.json`) |
| 2 | Cartographer | A **reverse knowledge tree**: from the target idea back to what a high-school graduate already knows (`02_knowledge_tree.json`) |
| 3 | Curriculum | The tree in teaching order, grouped into acts (`03_curriculum.json`) |
| 4 | Math director | Exact definitions, equations (MathTex-ready LaTeX) and checked numbers (`04_math.json`) |
| 5 | Storyboard | A shot list for one continuous 3D world; the camera is the narrator (`05_storyboard.json`) |
| 6 | Composer | One Manim `ThreeDScene` file (`06_scene_notes.json`, `scene.py`) |

The harness ([`harness.py`](src/mathfilm/harness.py)) runs the stages in order, gives each one the
request plus every earlier output, and keeps everything in a run folder. Before Manim runs the
scene, [`validation.py`](src/mathfilm/validation.py) checks it: it must parse, contain exactly
one Scene class, use no blocked imports or calls, and move the camera only with `move_camera()`.
If the check fails, the fault list goes back to the composer for a repair (up to `--max-repairs`).

The film is planned and written by **Google Gemini** through the official
[`google-genai`](https://pypi.org/project/google-genai/) SDK. All provider-specific code is one
function, `complete()` in [`llm.py`](src/mathfilm/llm.py). To use another model provider,
change that file only.

## Quick start

System packages (Ubuntu / Debian / WSL2):

```bash
sudo apt-get install -y build-essential pkg-config python3-dev python3-venv \
  libcairo2-dev libpango1.0-dev ffmpeg dvisvgm \
  texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended
```

macOS: `brew install python ffmpeg cairo pango pkg-config` and `brew install --cask mactex-no-gui`.

Install and test:

```bash
git clone https://github.com/gomateshwarab/Math2Manim.git
cd Math2Manim
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,render]"
python -m pytest                                    # offline tests, no API key needed
mathfilm run "Why is a^2 + b^2 = c^2?" --offline --render   # renders the sample film
```

Make a real film:

```bash
export GEMINI_API_KEY="your-key"        # from https://aistudio.google.com/apikey; never commit it
mathfilm doctor                         # checks manim, ffmpeg, latex and the key
mathfilm run "Why does 1 + 1/4 + 1/9 + ... equal pi^2/6?"            # plan only
mathfilm run "Why does 1 + 1/4 + 1/9 + ... equal pi^2/6?" --render -q l   # plan + 480p render
mathfilm runs                           # list runs
```

The default model is `gemini-3.8-flash`. Set `MATHFILM_MODEL` to use another Gemini model,
for example a Pro or Argon model for harder topics:

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | — | Your Gemini API key (required for real runs) |
| `MATHFILM_MODEL` | `gemini-3.8-flash` | Gemini model ID used by every stage |
| `MATHFILM_MAX_OUTPUT_TOKENS` | `32768` | Reply length limit; the composer writes a whole scene file |

## Commands

| Command | What it does |
|---|---|
| `mathfilm run PROMPT [--render] [-q l\|m\|h\|p\|k] [--max-repairs N] [--offline]` | Plan a film, write `scene.py`, and render it if `--render` is given |
| `mathfilm runs` | List the run folders with their status |
| `mathfilm doctor` | Check the tools and whether the API key is set (it never prints the key) |

## A run folder

```
runs/20261208-193528-why-is-a-2-b-2-c-2/
  manifest.json      status, stages, repairs, scene name, video path
  request.json       the request as given
  01_intent.json ... 06_scene_notes.json
  <stage>.raw.txt    the raw model reply of each stage
  scene.py           the generated Manim scene
  validation.json    result of the static check
  media/             Manim output (MP4)
```

Failed runs keep all their files, so you can see which stage to improve.

## Repository layout

```
src/mathfilm/
  agents/*.md      the six stage charters
  models.py        RunRequest and RunManifest (Pydantic) and file names
  stages.py        the ordered stage table
  llm.py           Gemini API call, JSON and Python extraction
  validation.py    static checks of the generated scene
  offline.py       fixed artifacts and scene for tests
  harness.py       runs stages, repairs, renders, writes the manifest
  cli.py           mathfilm run | runs | doctor
tests/             offline tests (run in CI on Python 3.10 and 3.12)
examples/hello.py  a minimal ThreeDScene to test your Manim installation
docs/              the build guide (ASD-STE100 PDF) and the showcase
```

## Make a showcase GIF and contact sheet

```bash
ffmpeg -i film.mp4 -vf "fps=12,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" film.gif
ffmpeg -i film.mp4 -vf "fps=1/5,scale=480:-1,tile=4x3" -frames:v 1 film-contact-sheet.png
```

![Offline sample contact sheet](docs/showcase/offline-sample-contact-sheet.png)

## Safety

The static check catches common faults. It is **not** a sandbox. Render model-written code
only in a container, a virtual machine or a user account without secrets.

## Build guide

[`docs/Math-To-Manim-Build-Procedure-ASD-STE100.pdf`](docs/Math-To-Manim-Build-Procedure-ASD-STE100.pdf)
explains every file in this repository step by step, in ASD-STE100 Simplified Technical English.

## Credit

The design (staged agents, the reverse knowledge tree, run folders with a manifest, static
checks with repair) follows [HarleyCoops/Math-To-Manim](https://github.com/HarleyCoops/Math-To-Manim)
by Christian H. Cooper. The code in this repository is a new, small implementation; it does
not copy that project's code.

## License

MIT. See [LICENSE](LICENSE).
