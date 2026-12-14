# Choosing the tool

The default is an HTML composition rendered by `scripts/render.py`: it needs only a browser and
ffmpeg, and every check in `scripts/check.py` works on its output.

| Deliverable | Build | Format notes |
| :--- | :--- | :--- |
| Intro or outro for videos | composition, `formats: ["mp4"]` | H.264, yuv420p, BT.709 tagged; match the edit's size and frame rate (whole-number rates only) |
| Title or lower third over footage | composition, `transparent: true`, `["mov"]` for editors, `["webm"]` for the web | mp4 has no alpha |
| GIF for a post or a README | composition, `["gif"]`, `gif_fps` 20 or 25, `gif_width` 480 to 800 | 256 colours per file: flat shapes and few gradients; size grows with area times frames, so keep it short |
| Looping background on a site | one self-contained HTML file (canvas), checked through an mp4 render plus `--live` | lighter than a video, sharp at any size; it must hold still under reduced motion |
| Looping video background | composition, `loop: true`, `["mp4", "webm"]` | the seam is checked on the decoded file |
| Animated chart | composition; take chart form from a charting skill if one is loaded, but the user's brand colours win | labels show only real values (rule 3) |

**Inside the page:**

- **SVG** for a logo: its own paths, drawn with `stroke-dashoffset`, scaled, masked or morphed.
- **Canvas** for many moving things: particles, flow fields, noise, data points.
- **DOM text** for words in a real font, positioned by your code from `t`.

**Other tools** (Remotion, Manim, Motion Canvas, Lottie, Rive, After Effects): use one only if it is
already installed or the user agrees to fetch it, or if they ask for its file type (a Lottie JSON,
an After Effects project). This skill does not build editable project files; say so. Whatever
renders the file, check it the same way:

```bash
python3 <skill-dir>/scripts/check.py <file> --fps 30 --duration 4 --beats 0,1.6,3 --colour '#0f766e'
```

`--fps` is the file's own frame rate (a GIF's too). Add `--loop` for a seamless loop, `--transparent`
for an alpha file and `--twin <second render>` when a second render is possible.
