# Ranzer

A terminal video player and font-aware ASCII renderer.

Ranzer converts local video into ANSI text, using ASCII characters and Unicode
blocks or Braille to reconstruct each frame directly in the terminal. It supports
24-bit RGB color, interactive playback and export to asciinema recordings.

The adaptive renderer goes beyond conventional brightness-based ASCII art. It
matches the shape of each character against the source image and fits separate
foreground and background colors, preserving detail that a simple character ramp
would otherwise lose.

Ranzer runs locally on the CPU. No GPU, video window or network service is required.

## Quick start

From the root of the repository, with Python 3.10 or newer installed:

```sh
python -m pip install .
ranzer "video.mp4" --preset ultra --auto-quality
```

Use a virtual environment if you are installing into a system-managed Python
installation. Platform-specific setup is covered below.

```sh
ranzer                                      # Select a video interactively
ranzer "video.mp4" --preset fast             # Lightweight playback
ranzer "video.mp4" --preset cinematic --audio --auto-quality
ranzer "video.mp4" --mode ascii --color mono # Grayscale ASCII
```

Press `Q` to quit. Audio is optional and requires `ffplay` on `PATH`.

## Installation

### Requirements

- Python 3.10 or later (3.13 is a reasonable choice for a fresh environment).
- A UTF-8, ANSI-compatible terminal; TrueColor support is recommended.
- A monospace font with the glyph coverage required by your chosen renderer.
- A local video readable by OpenCV.

OpenCV, NumPy and Pillow are installed with the Python package. Tkinter is
optional for file selection, and FFmpeg is optional for audio playback.

Installation instructions assume you have already cloned or downloaded the
repository. Run them from the directory containing `pyproject.toml`.

### Windows

Use PowerShell in Windows Terminal. If needed, install Python and Windows Terminal:

```powershell
winget install --id Python.Python.3.13 -e
winget install --id Microsoft.WindowsTerminal -e
```

Create an isolated environment and install Ranzer:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install .
ranzer --version
```

If activation is blocked, use the virtual environment directly rather than
changing your system's execution policy:

```powershell
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m ranzer "video.mp4" --preset ultra
```

For audio, install an FFmpeg distribution that includes `ffplay` (for example,
`winget install --id Gyan.FFmpeg -e`). Reopen the terminal and check
`ffplay -version`.

### Linux and macOS

Install Python and a suitable terminal font first. On Fedora Workstation or KDE:

```sh
sudo dnf install python3 python3-pip fontconfig dejavu-sans-mono-fonts
```

Optional Fedora packages: `python3-tkinter` for the file picker and `ffmpeg-free`
for audio, subject to the codecs available in that FFmpeg build. On other Linux
distributions or macOS, use the corresponding packages for your system.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
ranzer --version
```

If dependency installation fails on a newly released Python version, try a
compatible interpreter with binary wheels available (such as Python 3.13). Do
not install into Fedora's system Python with `sudo pip`.

### Running from source

Installing the CLI is not mandatory:

```sh
python -m pip install -r requirements.txt
python ranzer.py "video.mp4" --preset ultra
```

After package installation, `python -m ranzer` also works. The former
`termcinema` command and modules remain compatibility aliases; new scripts
should use `ranzer`. Uninstall the old `termcinema` distribution first if it
conflicts with the installed command.

## Rendering modes

Choose a renderer with `--mode`. These are different reconstruction algorithms,
not just different character palettes.

| Mode | Representation | Samples per cell |
| --- | --- | --- |
| `ascii` | Printable characters selected by luminance | 1 × 1 |
| `block` | Upper half-block with independent top and bottom colors | 1 × 2 |
| `quadrant` | Unicode quadrant patterns fitted with two colors | 2 × 2 |
| `braille` | Unicode Braille patterns fitted with two colors | 2 × 4 |
| `adaptive` | Font-aware glyph matching with fitted foreground and background colors | 2 × 4 to 6 × 12 |

Block mode is a good starting point for smooth color gradients and lower CPU
cost. Quadrant and Braille modes capture more spatial detail within a cell,
while adaptive mode searches for the character shape that best reconstructs it.

### Quality presets

Presets select a renderer and, where applicable, its sampling density, glyph
set and temporal stability.

| Preset | Renderer | Adaptive settings | Use case |
| --- | --- | --- | --- |
| `fast` | Block | — | Lightweight playback |
| `hd` | Quadrant | — | Geometric detail |
| `ultra` | Adaptive | 3 × 6, hybrid, 0.08 stability | General-purpose adaptive rendering |
| `cinematic` | Adaptive | 4 × 8, hybrid, 0.16 stability | Finer sampling and steadier glyphs |
| `insane` | Adaptive | 4 × 8, extended, 0.08 stability | Larger glyph search; higher CPU cost |

A video path without a preset or mode uses `ascii`. Running `ranzer` without a
video opens a file picker (or a terminal prompt) and offers `ultra` as the
default preset unless a mode or preset was already supplied.

Explicit `--mode`, `--detail`, `--glyph-set` and `--stability` options override
the selected preset.

## Usage

### Color and layout

```sh
ranzer "video.mp4" --mode braille --color truecolor
ranzer "video.mp4" --mode quadrant --color 256
ranzer "video.mp4" --mode ascii --color mono --ramp " .:-=+*#%@"
ranzer "video.mp4" --mode ascii --ascii-background --gamma 1.4
ranzer "video.mp4" --preset ultra --width 120 --height 40 --auto-quality
```

`truecolor` (the default) uses 24-bit RGB ANSI sequences. `256` maps colors to
the xterm palette, and `mono` uses grayscale colors from that palette.

Live playback fits the terminal automatically while preserving the video's
aspect ratio. Width and height are measured in character cells, not pixels.
They act as upper bounds; `--stretch` fills the selected grid instead.

For higher detail, maximize the terminal and reduce the font size. If the
picture looks stretched, adjust `--cell-aspect` to match the physical width of
a character divided by its height (default: `0.5`).

### Font-aware rendering

```sh
ranzer "video.mp4" --preset cinematic --detail 4 --glyph-set hybrid --auto-quality
ranzer "video.mp4" --mode adaptive --glyph-set ascii --stability 0
ranzer "video.mp4" --preset ultra --sharpen 0.2 --contrast 0.2
```

The adaptive renderer can discover a local font or accept an explicit font
file with `--font`. Set the terminal itself to the same font for the closest
match between the glyph masks and what is displayed.

On Linux with Fontconfig:

```sh
ranzer "video.mp4" --preset ultra --font "$(fc-match -f '%{file}' 'DejaVu Sans Mono')" --auto-quality
```

On Windows with Consolas:

```powershell
ranzer "video.mp4" --preset ultra --font "$env:WINDIR\Fonts\consola.ttf" --auto-quality
```

The `ascii` glyph set uses printable ASCII only; `hybrid` adds quadrant
patterns, and `extended` adds Braille. Higher sampling density and larger glyph
sets require more computation. Sharpening and local contrast enhancement are
optional and disabled by default.

### Playback controls

| Key | Action |
| --- | --- |
| `Space` | Pause or resume |
| `M` | Cycle rendering modes |
| `C` | Cycle color modes |
| `←` / `→` | Seek backward or forward five seconds |
| `+` / `-` or `↑` / `↓` | Increase or decrease playback speed |
| `R` | Restart video |
| `Q` / `Ctrl+C` | Exit |

```sh
ranzer "video.mp4" --preset fast --loop --no-status
ranzer "video.mp4" --preset ultra --speed 1.5 --audio --auto-quality
```

By default, playback can skip stale frames to catch up with the target frame
rate. `--auto-quality` additionally adjusts grid dimensions based on rendering
and terminal-output cost. Use `--no-drop` to preserve every frame when playback
timing is less important than frame completeness.

Audio playback uses a separate `ffplay` process that restarts after seeking,
pausing/resuming, changing speed or looping. Synchronization is best effort;
`--audio` cannot be combined with `--no-drop` or `--export`.

### Export to asciinema

```sh
ranzer "video.mp4" --preset ultra --width 100 --height 32 --export movie.cast --export-fps 15
asciinema play movie.cast
```

The export is an asciicast v2 file containing timestamped ANSI text output,
not a conventional video file. It can be replayed using the separately installed
[asciinema](https://asciinema.org/) CLI. Audio is not included.

Export does not need an interactive terminal. Without explicit dimensions, the
render fits within 100 columns by 32 rows. `--export-fps` limits the number of
rendered frames per source second; `--speed` changes the event timestamps.
The resulting file can be large, particularly at high resolutions and with
TrueColor enabled. Use smaller dimensions, a lower frame rate or fewer colors
if file size matters.

Existing exports are protected unless `--overwrite` is supplied. Ranzer writes
through a temporary sibling file before replacing the destination and refuses
to overwrite the source video.

## Command reference

Run `ranzer --help` for the complete CLI reference.

| Option | Description |
| --- | --- |
| `--preset NAME` | Select `fast`, `hd`, `ultra`, `cinematic` or `insane`. |
| `--mode NAME` | Select a rendering algorithm. |
| `--color MODE` | `truecolor` (default), `256` or `mono`. |
| `--width N`, `--height N` | Maximum render dimensions in terminal cells. |
| `--cell-aspect N` | Physical cell width/height ratio; default `0.5`. |
| `--stretch` | Fill the grid without preserving source aspect ratio. |
| `--font PATH` | Font file used by the adaptive renderer. |
| `--detail N` | Adaptive sample width, `2`–`6`; height is twice the width. |
| `--glyph-set NAME` | `ascii`, `hybrid` or `extended`. |
| `--stability N` | Adaptive glyph-change penalty, `0`–`1`. |
| `--sharpen N`, `--contrast N` | Adaptive image enhancements, `0`–`1`; default `0`. |
| `--ramp STRING` | At least two printable ASCII characters, darkest to brightest. |
| `--gamma N` | Positive ASCII brightness adjustment; default `1.0`. |
| `--ascii-background` | Add a muted colored backdrop in ASCII mode. |
| `--speed N` | Playback multiplier, `0.25`–`4`; default `1.0`. |
| `--auto-quality` | Adjust live render dimensions to measured rendering cost. |
| `--no-drop` | Preserve every source frame during playback. |
| `--no-status` | Hide the playback status and key hints. |
| `--loop` | Repeat live playback. |
| `--audio` | Enable optional `ffplay` audio. |
| `--export FILE` | Write an asciicast v2 recording instead of playing. |
| `--export-fps N` | Limit export sampling rate to a positive FPS value. |
| `--overwrite` | Allow replacement of an existing export. |
| `--version`, `--help` | Print version or CLI help. |

## How it works

```text
Local video
    │
    ▼
OpenCV decoder ──► Frame resize / RGB conversion
                           │
                           ▼
                    Cell reconstruction
                  ASCII / geometric / adaptive
                           │
                           ▼
                    ANSI text encoding
                       │         │
                       ▼         ▼
                   Terminal   Asciicast v2
```

For geometric modes, Ranzer groups RGB samples into cells and splits them along
the color channel with the greatest contrast. It uses the resulting binary mask
to select a quadrant or Braille pattern and averages the two color groups.
Half-block mode assigns the top and bottom sample colors directly.

The adaptive engine rasterizes printable ASCII glyphs using Pillow and caches
the resulting coverage masks. Quadrants and Braille use idealized geometric
masks. For each cell, it estimates foreground and background RGB values for
each candidate using least squares, clips them to the valid color range and
scores the reconstruction with a weighted squared-error metric. Native OpenCV
matrix multiplication processes candidates in batches rather than fitting every
cell and glyph in Python loops. An optional temporal penalty favors the previous
frame's glyph without freezing its colors.

The selected characters and colors are then encoded as ANSI escape sequences.
The encoder avoids repeating unchanged color settings within a row and caches
color sequences within each frame. Live playback uses a monotonic clock, an
alternate terminal screen and platform-specific keyboard handling.

## Project layout

```text
ranzer.py                 CLI, decoding, renderers, playback and export
ranzer_ultra.py           Font discovery, glyph masks and adaptive renderer
ranzer_audio.py           Optional ffplay process management
termcinema*.py            Backward-compatible entry points and imports
pyproject.toml            Package metadata and CLI entry points
requirements.txt          Runtime dependencies
tests/test_termcinema.py  Renderer, compatibility and export tests
.github/workflows/ci.yml  Cross-platform test and build workflow
```

## Development

Install in editable mode inside your virtual environment:

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m ranzer --version
```

Build and validate the distribution locally:

```sh
python -m pip install build twine
python -m build
python -m twine check dist/*
```

The GitHub Actions workflow defines a test and build matrix for Ubuntu, Windows
and macOS with Python 3.10, 3.12 and 3.13, plus Fedora 44 and 45 container jobs.
The presence of a CI configuration does not establish successful runs on every
platform.

When reporting a rendering or playback issue, include the terminal emulator,
font, OS, Python version, Ranzer command, and relevant error output. For visual
or timing issues, a small reproducible video or recording is particularly useful.

## Limitations and troubleshooting

Ranzer is a CPU-based renderer. It approximates video with character cells and
does not guarantee pixel-identical output or real-time playback at a particular
frame rate. The terminal's own rendering speed and font coverage matter as much
as the selected preset. Codec support depends on the installed OpenCV build;
timing uses the decoder's reported FPS rather than individual presentation
timestamps, so variable-frame-rate footage can drift. Audio device playback and
native desktop behavior are not established by the automated tests.

| Problem | What to try |
| --- | --- |
| Playback is slow | Use `--preset fast`, lower the grid size or enable `--auto-quality`. |
| Glyphs look wrong | Match the font with `--font`, or use ASCII-only rendering. |
| Raw escape sequences appear | Use an interactive ANSI-compatible terminal instead of an IDE output pane. |
| Colors look wrong | Try `--color 256` and check terminal color support. |
| Video cannot be opened | Check the local path and codec; quote paths containing spaces. |
| File picker is unavailable | Pass the video path directly or use the terminal prompt. |
| `ffplay` is missing or audio drifts | Check `ffplay -version`, reduce render cost, or omit `--audio`. |
| `ranzer` is not found | Activate the environment, reinstall the package, or use `python -m ranzer`. |

