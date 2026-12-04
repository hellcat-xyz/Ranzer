# Ranzer 2.0.1 — ULTRA

Turn local video into moving, full-color terminal text. No GUI or video window is required.

## Getting started

Ranzer renders local videos as real ANSI terminal text using ASCII and Unicode
characters with up to 24-bit RGB colors. The current release is a Python-only
CPU renderer; Rust, a GPU, and a separate video window are not required.

### Requirements

- Python 3.10 or newer (64-bit Python 3.13 is a good starting point for a new installation).
- A modern interactive terminal with UTF-8, ANSI escape sequences, and TrueColor support.
- A monospace font with Unicode block and Braille coverage for the corresponding modes.
- A local video file in a format supported by OpenCV (e.g. MP4 or WebM).
- Optional: Tkinter for the graphical video picker; FFmpeg with `ffplay` for sound.
- Internet access for installing dependencies; local video playback works offline afterward.

Start from the extracted Ranzer source archive or your existing project checkout.
The project root is the directory containing `ranzer.py`, `requirements.txt`,
and `pyproject.toml`. Run all installation commands from that directory unless
otherwise indicated. No PyPI publication is required for a local installation.

## Windows 11 setup

### 1. Install Python, Windows Terminal and Git

Open PowerShell. If you do not already have these applications, install them
using Windows Package Manager:

```powershell
winget install --id Python.Python.3.13 -e
winget install --id Microsoft.WindowsTerminal -e
winget install --id Git.Git -e
```

Git is optional for playback, but useful for applying patches and development.
Alternatively, download Python from <https://www.python.org/downloads/windows/>
(use the 64-bit installer on x64 Windows and keep Tcl/Tk and pip enabled).
Windows Terminal may already be installed. Close and reopen the terminal after
installing applications to refresh PATH.

```powershell
py -3.13 --version
```

If you already have another compatible Python version, use `py --version` and
replace `py -3.13` in the commands below with the launcher for that version.
If `py` is unavailable but `python` is available, use `python` instead.

### 2. Open the project and create a virtual environment

For example, if you extracted Ranzer to Downloads:

```powershell
cd "$HOME\Downloads\ranzer"
Get-ChildItem
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Change the example directory to your actual project path, including any nested
folder created during extraction. If PowerShell blocks script activation, either
use the no-activation commands below or allow local scripts for this session only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If policy is managed by your organization, do not override it; use the virtual
environment's executable directly.

### 3. Install Ranzer

```powershell
python -m pip install --upgrade pip
python -m pip install .
ranzer --version
ranzer --help
```

Expected version: `Ranzer 2.0.1`. Installing the project also installs OpenCV,
NumPy and Pillow. For active development, use `python -m pip install -e .`
instead. For script-only use, `python -m pip install -r requirements.txt` and
`python ranzer.py` are sufficient, but do not install the `ranzer` CLI entry point.

If you cannot activate the environment, the equivalent installation and launch are:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m ranzer --version
.\.venv\Scripts\python.exe -m ranzer
```

### 4. Optional: install audio support

Silent video playback does not need a separate FFmpeg installation. To enable
`--audio`, install a build containing `ffplay`:

```powershell
winget install --id Gyan.FFmpeg -e
```

Open a new terminal, then verify:

```powershell
ffplay -version
```

If WinGet is unavailable, get a Windows build through
<https://ffmpeg.org/download.html>, extract it and add its `bin` directory
(containing `ffplay.exe`) to your user PATH. Open a new terminal to verify again.
For the file picker, check Tkinter with `python -m tkinter` from the virtual
environment; a small test window should appear. Close it before running Ranzer.
The program can prompt for a path if the picker is unavailable.

### 5. Play your first video

Open Windows Terminal with PowerShell, return to the project directory, and
activate the virtual environment again if you opened a new shell.

```powershell
.\.venv\Scripts\Activate.ps1
ranzer
ranzer "video.mp4" --preset ultra --auto-quality
ranzer "$HOME\Videos\example.mp4" --preset cinematic --audio --auto-quality
```

The first command opens a file picker (or text prompt), then asks for a quality
preset. Use the other commands as alternatives, replacing the video paths with
real files. The last command requires the optional audio setup. Press `Q` to
exit playback before entering another command.

For the best appearance, use Windows Terminal with Consolas or another
monospace font that supports the required glyphs, maximize the window or press
`F11`, and zoom out with `Ctrl` + `-`. For adaptive rendering with Consolas:

```powershell
ranzer "video.mp4" --preset ultra --font "$env:WINDIR\Fonts\consola.ttf" --auto-quality
```

Set the terminal's actual font to Consolas as well; a font mismatch reduces
adaptive-rendering accuracy.

## Fedora Linux setup

These instructions target regular Fedora Workstation and KDE installations
using DNF, including Fedora 44 and 45. The included CI workflow targets those
releases, but native Fedora desktop playback has not yet been verified. On
Atomic editions (e.g. Silverblue or Kinoite), prefer a Fedora Toolbox container
for the development environment rather than treating the host as a DNF system.

### 1. Install system dependencies

```bash
sudo dnf install python3 python3-pip git fontconfig dejavu-sans-mono-fonts
python3 --version
fc-match monospace
```

Git is needed only for patching or source control. Fontconfig and DejaVu Sans
Mono provide font discovery and a suitable adaptive-rendering font.

Optional: install the file picker and audio player separately so neither is
required for silent playback:

```bash
sudo dnf install python3-tkinter
sudo dnf install ffmpeg-free
ffplay -version
```

If you already have a different FFmpeg distribution with `ffplay`, keep it;
there is no need to install a conflicting package. Fedora's FFmpeg package has
codec restrictions, so audio support can vary by file. See the
[Fedora package listing](https://packages.fedoraproject.org/pkgs/ffmpeg/ffmpeg-free/)
for details.

### 2. Open the project and create a virtual environment

```bash
cd ~/Downloads/ranzer
ls
python3 -m venv .venv
source .venv/bin/activate
```

Replace the example path with your real project directory. The virtual
environment avoids modifying Fedora's system Python or using `sudo pip`.

### 3. Install and verify Ranzer

```bash
python -m pip install --upgrade pip
python -m pip install .
ranzer --version
ranzer --help
python -c 'from ranzer_ultra import find_font; print(find_font())'
```

Expected version: `Ranzer 2.0.1`. To work on the source without reinstalling after
every edit, use `python -m pip install -e .` instead of the normal installation.
If your Fedora system Python is too new for an available dependency wheel,
use a compatible side-by-side Python version rather than replacing system Python.
For example, if your Fedora repositories provide `python3.13`:

```bash
sudo dnf install python3.13
python3.13 -m venv .venv313
source .venv313/bin/activate
python -m pip install --upgrade pip
python -m pip install .
```

The optional Tkinter module must match the chosen interpreter. If unavailable,
use a video path directly or the text prompt.

### 4. Play your first video

```bash
ranzer
ranzer "video.mp4" --preset ultra --auto-quality
ranzer "$HOME/Videos/example.mp4" --preset cinematic --audio --auto-quality
```

These are alternative launch commands; use your real video path and omit
`--audio` if you did not install `ffplay`. When opening a new terminal, return
to the project directory and run `source .venv/bin/activate` first (or activate
`.venv313` if you used that environment).

Use a modern terminal such as GNOME Terminal, Konsole, Kitty or WezTerm. Set
its font to DejaVu Sans Mono or another suitable monospace font, then maximize
and zoom out for more detail. To match the adaptive renderer to DejaVu Sans Mono:

```bash
ranzer "video.mp4" --preset ultra --font "$(fc-match -f '%{file}' 'DejaVu Sans Mono')" --auto-quality
```

To verify the optional file picker from a graphical session, run
`python -m tkinter`. On headless sessions, Ranzer falls back to asking for a
path in the terminal. In non-interactive sessions a video path is required.

## Troubleshooting (Windows and Fedora)

| Problem | Solution |
| --- | --- |
| `ranzer` is not recognized / command not found | Activate the correct virtual environment, install with `python -m pip install .`, or use `python -m ranzer`. |
| Python module not found (`cv2`, `numpy`, `PIL`) | Use the same interpreter to install and run: `python -m pip install .`. |
| `externally-managed-environment` (Fedora) | Create and activate a virtual environment; do not use `sudo pip` or bypass system package protections. |
| Dependency installation fails or tries to compile OpenCV | Upgrade pip and use a supported Python version/architecture with available binary wheels. |
| `video file not found` | Check the path and wrap paths containing spaces in double quotes. |
| Unable to open video / codec error | Try another local video, such as an MP4 with a supported H.264 stream. Codec support depends on the OpenCV build. |
| `ffplay` missing | Install FFmpeg with `ffplay`, reopen your shell and run `ffplay -version`, or omit `--audio`. |
| File picker is missing | Install Tkinter for your Python version or enter the video path directly. |
| Font missing or strange characters | Install a suitable monospace font, select it in the terminal, pass its path with `--font`, or try `--mode ascii`. |
| Escape codes or incorrect colors | Run inside an interactive ANSI-compatible terminal, not an IDE output pane; try `--color 256` if necessary. |
| Playback is choppy | Use `--preset fast`, reduce `--width`/`--height`, or enable `--auto-quality`. The insane preset is CPU intensive. |
| Video is stretched | Keep `--stretch` off and adjust `--cell-aspect` to match your terminal font. |
| Audio drifts | Use a smaller grid or faster preset. Audio synchronization is best-effort; `--audio` cannot be used with `--no-drop` or `--export`. |

### Upgrade or uninstall

After applying a source update, activate the environment and run
`python -m pip install .` again (not necessary for ordinary source edits in an
editable installation). The previous `termcinema` distribution should be
uninstalled before installing Ranzer because both provide the legacy CLI alias.
If needed, run `python -m pip uninstall termcinema` then reinstall Ranzer.

To remove the installed package, use `python -m pip uninstall ranzer`. To leave
the virtual environment, run `deactivate`. The old `python termcinema.py` and
`termcinema` entry points remain compatibility aliases; prefer `ranzer` or
`python ranzer.py` for new usage.

## Modes

| Mode | Representation | Detail per terminal cell |
| --- | --- | --- |
| ascii | Printable ASCII brightness ramp | 1 sample, one foreground color |
| braille | Unicode Braille dot patterns | 2 × 4 samples, two colors |
| quadrant | Unicode quadrant blocks | 2 × 2 samples, two colors |
| block | Unicode upper half block | 1 × 2 samples, two independent colors |
| adaptive | Font-aware shape matching | 2 × 4 to 6 × 12 samples, two fitted RGB colors |

Braille and quadrant modes approximate the samples with two RGB colors per character. Block mode gives the most direct color reproduction, while Braille has finer spatial detail. ASCII mode is the classic symbols-only look. These are approximations, not pixel-perfect video. Font shape and terminal aspect ratio affect the result.

```sh
python ranzer.py video.mp4 --mode braille --loop
python ranzer.py video.mp4 --mode block --width 160
python ranzer.py video.mp4 --mode ascii --ascii-background --gamma 1.4
python ranzer.py video.mp4 --mode quadrant --color 256
python ranzer.py video.mp4 --mode ascii --color mono --ramp " .:-=+*#%@"
```

Truecolor (24-bit RGB) is the default. `--color 256` selects the xterm palette and `--color mono` renders grayscale. In live playback, dimensions automatically fit the terminal, with optional width and height caps. Use `--cell-aspect 0.48` to compensate for font proportions, or `--stretch` to fill the grid. Zoom your terminal out for more detail, or reduce `--width` if playback is slow.

## Live controls

| Key | Action |
| --- | --- |
| Space | Pause/resume |
| M | Cycle rendering modes |
| C | Cycle color modes |
| Left / Right | Seek backward / forward five seconds |
| + / - or Up / Down | Adjust playback speed (0.25×–4×) |
| R | Restart |
| Q / Ctrl+C | Exit |

Other options: `--no-status`, `--no-drop` (preserve every frame even if playback becomes slower than real time), `--speed 1.5`, `--loop`.

## Export a terminal video

```sh
python ranzer.py video.mp4 --mode braille --width 120 --height 40 --export movie.cast --export-fps 15
```

The output is an asciinema v2 recording containing timestamped ANSI text frames. With the separate asciinema CLI installed, use `asciinema play movie.cast`. Export defaults to the source frame rate unless capped. Existing outputs are protected unless `--overwrite` is supplied. Recordings can be very large, particularly with truecolor. Reduce width, height, color depth, or export FPS to save space.

## Limitations

Optional audio playback uses ffplay with best-effort synchronization; asciicast export is visual-only. Timing is based on the video decoder's reported average FPS; variable-frame-rate footage may not match original timestamps exactly. The video codec must be supported by the installed OpenCV build. Playback performance depends on terminal throughput and CPU speed. Unicode modes require suitable fonts; some terminal emulators may display them differently. No guarantee of pixel-identical reproduction or real-time 60 FPS.

Run `python ranzer.py --help` for all flags.


## ULTRA engine (v2)

After completing the platform-specific setup above, choose a preset. Run `ranzer` without arguments for interactive selection. All commands below assume your virtual environment is active.

| Preset | Renderer | Intended use |
| --- | --- | --- |
| fast | Half-block | Fast direct RGB playback |
| hd | Quadrants | Geometric details with two colors |
| ultra | Adaptive, 3 × 6, ASCII + blocks | Balanced font-aware rendering |
| cinematic | Adaptive, 4 × 8, ASCII + blocks | Finer sampling and steadier glyphs |
| insane | Adaptive, 4 × 8, ASCII + blocks + Braille | Largest candidate search; much slower |

```sh
ranzer "video.mp4" --preset ultra --auto-quality
ranzer "video.mp4" --preset cinematic --width 160 --sharpen 0.2 --auto-quality
ranzer "video.mp4" --preset insane --width 100 --no-status
ranzer "video.mp4" --mode adaptive --glyph-set ascii
ranzer "video.mp4" --preset cinematic --audio --auto-quality
ranzer "video.mp4" --preset insane --width 160 --height 50 --export movie.cast --export-fps 15
```

Adaptive rendering rasterizes ASCII glyph shapes from a local monospace font using Pillow, then uses native OpenCV matrix operations to fit two RGB colors per glyph and select the lowest weighted reconstruction error. Unicode blocks and Braille use idealized coverage masks. Use `--font` to match the font in your terminal (a font file is not shipped). Windows defaults to Consolas, macOS to Menlo, and Linux attempts DejaVu Sans Mono or Liberation Mono. Use a modern terminal with TrueColor and suitable Unicode fallback glyphs. Set `--glyph-set ascii` to exclude Unicode, `--detail 2` through `6` for sample density, `--stability 0` to disable glyph stabilization, `--sharpen 0.2` to sharpen, or `--contrast 0.2` to enhance local luminance contrast. Enhancements default to off to preserve the original colors. Explicit mode/detail/glyph-set/stability options override the preset.

`--auto-quality` changes the live grid size based on measured rendering cost. With it disabled, normal frame dropping still applies unless `--no-drop` is used. The best-looking mode varies by source and font; the block engine can be more color-accurate for smooth scenes. Large grids, especially extended mode, can be slow. Native CPU vectorization is used; there is no GPU backend. Exact pixel matching and a guaranteed FPS are not possible. `--audio` requires an external FFmpeg installation with `ffplay` on PATH. Audio restarts on seek, speed change, pause/resume and looping; startup delays and variable frame rates can cause drift. Audio device output has not been verified. Audio is incompatible with `--no-drop` and `--export`.

## Development and release

Activate the virtual environment using the Windows or Fedora instructions above.
The commands below work on both systems. Start with a clean `dist/` directory
when building a new release.

```sh
python -m pip install . build twine
python -m unittest discover -s tests -v
python -m build
python -m twine check dist/*
python -m twine upload --repository testpypi dist/*
```

The included GitHub Actions workflow configures source tests and distribution builds on Ubuntu, Windows and macOS, plus Fedora container tests. Fedora jobs must run successfully before claiming Fedora has been verified. Before public release, confirm the distribution name is available, choose a license and add its file and metadata, add repository/project URLs, run CI and manually test Windows/macOS playback and optional audio. This is a beta, not a claim of cross-platform production readiness. The project has not been uploaded to PyPI. Avoid committing API tokens.
