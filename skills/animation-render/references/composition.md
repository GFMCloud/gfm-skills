# Composition contract

A composition is a folder with `index.html` and `motion.json`. `scripts/render.py` loads the page
in headless Chromium, calls `window.seek(t)` for each frame and takes a screenshot, then encodes
with ffmpeg. `scripts/check.py` reads the same `motion.json`.

## motion.json

| Field | Meaning | Default |
| :--- | :--- | :--- |
| `width`, `height` | even pixel sizes | required |
| `fps` | whole frames per second, 1 to 60 (24, 25, 30 or 60; for a 29.97 or 23.976 edit render 30 or 24 and let the editor conform it) | required |
| `duration` | seconds; for a loop, the period, and `duration x fps` must be whole | required |
| `loop` | `true` for a seamless loop | `false` |
| `formats` | any of `mp4`, `webm`, `mov`, `gif`, `png` (a folder of frames) | `["mp4"]` |
| `transparent` | alpha background; webm (VP9) or mov (ProRes 4444), never mp4 | `false` |
| `gif_fps` | GIF frame rate; use 10, 20, 25 or 50 (GIF delays are hundredths of a second). The GIF's frames are captured at this rate | 25 |
| `gif_width` | GIF width; height follows | the composition width |
| `gif_loop` | GIF loops forever | `true` |
| `beats` | `[{"at": seconds, "show": "what must be visible"}]`, in time order | required |
| `colours` | brand colours as `#rrggbb`, measured in the decoded file | `[]` |
| `poster` | time of the poster frame, written as `motion.poster.png` | 0 |
| `audio` | `{"file": "assets/x.wav", "at": seconds, "volume": 0 to 1}` | none |

## index.html

```html
<style>html, body { margin: 0; overflow: hidden; } canvas { display: block; }</style>
<canvas id="c" width="1920" height="1080"></canvas>
<script>
const T = 8, c = document.getElementById('c'), g = c.getContext('2d');
function state(t) { const a = 2 * Math.PI * t / T; return {x: 960 + 300 * Math.cos(a), y: 540 + 200 * Math.sin(a)}; }
function draw(t) { const s = state(t); /* clear, then draw everything from s and t */ }
window.seek = t => draw(t);                        // may be async; must finish drawing before it returns
window.probe = t => { const s = state(t); return [s.x, s.y]; };   // loops: the numbers that move
draw(0);
</script>
```

- **Pure.** Each frame is redrawn from scratch: clear the canvas first, never fade the last frame
  for a trail (render.py redraws frames out of order and fails if they differ; it and the render-twice
  check catch most, not every, slip). CSS animations and transitions fail the dry run. Everything drawn comes from `t`: no `Date.now`, `performance.now`, unseeded
  `Math.random`, CSS animation or transition, or autoplaying media. Use a seeded generator (for
  example mulberry32) for noise and particles, seeded once at load.
- **Easing in code.** Write easing as functions of `t` (cubic, back, a cubic-bezier solver), not as
  CSS. Clamp each tween's progress to 0..1 so a seek past its end holds the final pose.
- **Fonts and images local.** `@font-face` with a relative `src`; render.py loads every declared
  face and waits for images before the first frame. A system font is a stand-in: say so. A font
  file copied from this machine is for rendering only; say so if the composition is handed over.
- **Margins.** The page is the frame: `html, body { margin: 0 }`, and nothing larger than the
  frame (render.py warns on both).
- **Text as text.** Keep a wordmark as the logo's own paths when the SVG has them; otherwise set
  it in the brand font and say which.
- **Loops.** Frames are taken at `t = i / fps` for `i = 0 .. n-1`; frame `n` would be frame 0 again
  and is never rendered. Make every moving value periodic in `T`: `cos` and `sin` of
  `2 * PI * t / T`, or a drift `(t / T + offset) % 1` across a pattern that tiles. `probe(t)` is
  required for a loop: it returns those values, for every layer that moves (one sample particle per
  system is enough), as an array of numbers that change smoothly
  (positions, angles; for a phase that wraps from 1 back to 0, return `cos` and `sin` of
  `2 * PI * phase` instead), and check.py compares their positions and velocities at `0` and `T`.
- **A page that plays itself** (a live background on a site): drive it with `requestAnimationFrame`
  calling `draw((now / 1000) % T)`, but only when `!window.MOTION_RENDER` (render.py sets it, so
  the page's own clock never fights `seek`) and when the viewer has not asked for reduced motion
  (`matchMedia('(prefers-reduced-motion: reduce)')`); in that case draw the poster frame once.
  Keep it one file: inline the script and style, no network requests. Size the canvas to its
  container on load and on resize (cover it, like `background-size: cover`, at the device pixel
  ratio) and draw in design units scaled to fit; render.py renders it at `width` x `height`.
- **Transparent.** `html, body { background: transparent }` and set `"transparent": true`.
