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
                                            +-------------------+
                                            |                   |
                                            v                   v
                         Lean companion: Companion.lean    manim -> MP4
                         static check (+ lake env lean) + repair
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

## The Lean companion

Every film also gets a **companion Lean 4 file**, `Companion.lean`. The film does not
depend on it; the file is a check on the film.

1. The math director lists every claim the film says is true, with an id (`claims` in `04_math.json`).
2. The Lean author ([`agents/lean.md`](src/mathfilm/agents/lean.md)) reads every stage output and
   `scene.py`, and writes one theorem for each claim that it can prove with Mathlib. A claim that
   it cannot prove is left out and listed as `omitted`, never stated with `sorry`. Every number
   that the film shows is checked with `#guard` in a `Numeric` namespace. The file ends with
   `#print axioms`. The claim map goes to `07_lean_claims.json`.
3. [`companions.py`](src/mathfilm/companions.py) checks the file statically: only `import Mathlib`,
   no `sorry`, `admit`, `axiom`, `native_decide`, `unsafe`, `@[extern]` or `@[implemented_by]`,
   at least one theorem, and a `#print axioms` audit.
4. If `MATHFILM_LEAN_PROJECT` names a Lake project that requires Mathlib, the Lean kernel checks
   the file with `lake env lean`. The `#print axioms` output must show only `propext`,
   `Classical.choice` and `Quot.sound`; `sorryAx` or any other axiom is a failure.
5. Failures go back to the Lean author for repair (up to `--max-repairs`).

The result is in `manifest.json` under `companions.lean.status`:

| Status | Meaning |
|---|---|
| `passed` | The Lean kernel accepted the file and the axiom audit is clean |
| `static_only` | The static check passed; no Lean project is set, so the kernel did not run |
| `failed` | The file still has faults after all repairs (see `failures`). The film is not affected |

A proved theorem shows that the formal statement is true. It does not show that the formal
statement says what the film says; read the claim map and the theorem statements.

To set up the kernel check once (this downloads the prebuilt Mathlib cache, several GB):

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
lake +leanprover-community/mathlib4:lean-toolchain new mathfilm-lean math
cd mathfilm-lean && lake exe cache get && cd ..
export MATHFILM_LEAN_PROJECT="$PWD/mathfilm-lean"
mathfilm doctor                    # shows the Lean project, lean-toolchain and lake
mathfilm lean runs/<run-id>        # check an earlier run's Companion.lean again
```

Use `mathfilm run ... --no-lean` to make a film without the companion (one model call fewer).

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
| `MATHFILM_LEAN_PROJECT` | — | Lake project that requires Mathlib; enables the Lean kernel check |
| `MATHFILM_LEAN_TIMEOUT` | `900` | Seconds that `lake env lean` may take for one file |

## Commands

| Command | What it does |
|---|---|
| `mathfilm run PROMPT [--render] [-q l\|m\|h\|p\|k] [--max-repairs N] [--offline] [--no-lean]` | Plan a film, write `scene.py` and `Companion.lean`, and render it if `--render` is given |
| `mathfilm runs` | List the run folders with their status and Lean status |
| `mathfilm lean RUN_DIR` | Check the `Companion.lean` of an earlier run again |
| `mathfilm doctor` | Check the tools, the Lean project and whether the API key is set (it never prints the key) |

## A run folder

```
runs/20261208-193528-why-is-a-2-b-2-c-2/
  manifest.json      status, stages, repairs, scene name, video path
  request.json       the request as given
  01_intent.json ... 06_scene_notes.json
  <stage>.raw.txt    the raw model reply of each stage
  scene.py           the generated Manim scene
  validation.json    result of the static check
  07_lean_claims.json  which film claims the Lean file proves, and which it omits
  Companion.lean     the Lean 4 + Mathlib companion file
  lean.raw.txt       the raw reply of the Lean author (and lean.repairN.raw.txt)
  lean_build.log     output of lake env lean (only when MATHFILM_LEAN_PROJECT is set)
  media/             Manim output (MP4)
```

Failed runs keep all their files, so you can see which stage to improve.

## Repository layout

```
src/mathfilm/
  agents/*.md      the six stage charters and the Lean author charter (lean.md)
  models.py        RunRequest and RunManifest (Pydantic) and file names
  stages.py        the ordered stage table
  llm.py           Gemini API call, JSON and Python extraction
  validation.py    static checks of the generated scene
  companions.py    the companion table: Lean static check, lake build, axiom audit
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
