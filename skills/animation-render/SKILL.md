---
name: animation-render
description: Renders and checks a standalone animation frame by frame. Use when explicitly named for a logo reveal, title sequence, looping background, animated chart or GIF. Not for UI transitions, launch clips, story videos, explainers or editing footage.
license: MIT
metadata:
  status: draft
---

# Animation render

Make an animation where the motion is the deliverable: a logo reveal, a title sequence, a looping
background, an animated chart, a GIF. Usually 2 to 30 seconds. The user gets the finished file, a
poster frame chosen on purpose, and a report of what was measured and what still needs their eye.

**Your reply starts with `Motion: <file> (<format>, <width>x<height>, <seconds> s, loops | plays once)`
or `Motion: not rendered (<reason>)`.** With several formats, name the main file there and list the
rest under it; a live page is `Motion: <output>/motion.html (live page, <width>x<height> design size,
<seconds> s, loops)`. Transitions inside an app or site (a screen change, a hover, a menu) are not
this skill's job: that motion belongs to the page's own code.

**Five rules that hold in every step:**

1. **Real material first.** Logos, words and colours come from the user: files they name, the logo
   itself, their notes. List anything missing. Never invent a logo, a brand colour, a tagline or a
   number; a stand-in you had to pick is named as one in the reply.
2. **Every frame is a function of time.** `seek(t)` draws the frame at `t` from `t` alone: no
   clock, no unseeded random, no CSS animations or transitions, no autoplaying video. Seeded random
   and your own easing functions are fine. This is what makes a render repeatable and checkable.
3. **A number on screen is a number from the source.** In an animated chart, a label shows a value
   only once its point has landed, or steps from one real value to the next. Never show a tweened
   in-between number that is not in the data.
4. **Nothing remote, nothing installed without asking.** Copy fonts and images into the
   composition. Playwright, Chromium and ffmpeg are the tools; if one is missing, ask before
   installing it. A refusal is final: stop and give the user the commands.
5. **Write only in the output folder.** `motion-output/` in the working folder, or
   `motion-output-YYYY-MM-DD-HHMMSS/` if that exists. The composition goes in its `composition/`,
   scratch in its `work/`. Never write this skill's path into an output file.

`<skill-dir>` below is the folder holding this `SKILL.md`. Running its scripts is part of using it.

## 0. Read the request

| What | How to tell | Default |
| :--- | :--- | :--- |
| Output | "GIF", "for my videos" (mp4), "over my footage" (transparent mov or webm), "on my site" (a live page, one self-contained file) | mp4 |
| Size | stated, or from where it will live | 1920x1080; GIF 800 wide; square or vertical if the feed is named |
| Length | stated in seconds | reveal 3 to 5 s, loop 6 to 10 s, chart 8 to 12 s |
| Seamless loop (`loop: true`) | "seamless", "looping", "background" | only for a loop the user asked for; a GIF repeats anyway (`gif_loop`), so a chart GIF that rebuilds from empty is `loop: false` |
| Sound | only from a file the user gives; asked for a sting with no file, ask for one or deliver it silent and say so | none |

A 30 to 60 second video that explains a product or tells a story, or a launch clip with music
about a project, is a different job: say so and stop, rather than stretching this one.

## 1. Material

List the user's files and read the ones the request names. From a logo SVG, take its paths and
exact fill and stroke colours. From brand notes, take colours, fonts and words. Write down what is
missing (a font file, a second colour, the exact tagline) and what stand-in you will use.

## 2. Beats

Before any animation code, write `<output>/composition/motion.json` (fields in
[references/composition.md](references/composition.md)) with the **beats**: each one a time and
what must be visible then, specific enough to check in a still. For example:

```json
"beats": [
  {"at": 0.0, "show": "poster: the mark's outline in teal on paper, name not yet shown"},
  {"at": 1.6, "show": "mark filled, name starting to rise"},
  {"at": 3.0, "show": "full logo and name settled, held to the end"}
]
```

- **The first frame is chosen, not left over.** It is the thumbnail and what people see before
  play. A blank frame there is a defect unless the user asked for a fade from black (then pass
  `--flat-start-ok` to the check and say so in the reply). A transparent
  overlay may start empty; set its `poster` to a time when the title is on screen.
- **A reveal ends on a hold** of at least 0.8 s of the finished logo, so the end reads (the check
  warns under 0.8 s).
- **A loop names its period and what returns.** Motion is a periodic function of `t / duration`;
  never ease in and out to the start position (that reverses speed at the seam and reads as a
  bounce).
- List the brand colours in `colours`: the check finds a solid area of each one in the decoded
  file. Leave out a colour you use only translucently or as hairlines (it never appears as itself)
  and say so in the reply.

## 3. Pick the tool

Read [references/tools.md](references/tools.md). The default is an HTML page drawing with canvas or
SVG from `seek(t)`, rendered by `scripts/render.py`; it covers mp4, webm, mov, GIF and PNG frames.

## 4. Build

Write `composition/index.html` to the contract in
[references/composition.md](references/composition.md): `window.seek(t)`, and for a loop
`window.probe(t)` returning the numbers that move, one or more for every moving layer (required
for a loop; the check fails without it). Then:

```bash
python3 <skill-dir>/scripts/render.py <output>/composition --dry-run
python3 <skill-dir>/scripts/render.py <output>/composition --stills beats
```

Open every still in `<output>/work/stills/` and compare it with its beat. Fix text that overflows,
shapes that clip, colours that are off, then rerun the stills.

## 5. Render twice

```bash
python3 <skill-dir>/scripts/render.py <output>/composition
python3 <skill-dir>/scripts/render.py <output>/composition --out-dir <output>/work/twin
```

After any edit, run both again. A 1080p loop in several formats can take minutes: run it in the
background or with a long timeout. The first writes `motion.<ext>` in `<output>/` for each format and `motion.poster.png` (a GIF is captured
at its own `gif_fps`, so no frame is dropped or doubled); the second is a fresh render to compare
against. Each render also redraws three frames out of order and fails if they differ: a page that
carries drawing from one frame to the next (trails, accumulation) is wrong even when two renders
match.

## 6. Check

```bash
python3 <skill-dir>/scripts/check.py <output>/motion.mp4 --composition <output>/composition \
  --twin <output>/work/twin/motion.mp4
```

Run it on every format you deliver; a `png` frames folder is `<output>/motion-frames/` and its twin
`<output>/work/twin/motion-frames/`. It decodes the file and checks: length and size; the two
renders match frame for frame; the first frame has content; the end holds; each brand colour is
present after encoding; for a loop, the seam on pixels and velocity and on `probe(t)` positions and
velocity; GIF looping and frame timing; audio length, onset and loudness. Seam and end hold are
judged on the lossless frames the file was encoded from when they sit next to it and match it, so
an encoder's keyframe is reported as a WARN, not failed. It writes a contact sheet of stills around
every beat, every other big change and a loop's wrap to `<output>/work/check-<format>/`. **Open the
contact sheet and look at it.** Fix every FAIL and rerun steps 5 and 6. When the deliverable is the
page itself, add `--live`: it must be one file, play by itself and hold a still frame for a viewer
who asks for reduced motion.

## 7. Deliver

- A live page is delivered as one self-contained file: copy `composition/index.html` to
  `<output>/motion.html` after checking it loads nothing from outside the file.
- For a chart, read every number on screen in the stills against the source data and say so; no
  script checks rule 3.
- For a live page, `motion.mp4` is the check render: deliver `motion.html` and offer the mp4 only
  as a fallback.
- Reply with the first line above, then: what each beat shows; the check's results with their
  numbers (and any WARN you left, with why); stand-ins and missing material; and **Needs your
  eye**: watching at full speed (easing, pace, reading time), the contact sheet, and playing it
  where it will live.

## Stop when

- The request is a story video, explainer or launch clip (step 0): say which job it is and stop.
- A tool is missing and the user has not agreed to install it: stop after the composition and the
  dry run, and give the exact render and check commands.
- `check.py` still fails after three rounds of fixes: hand back its report and the composition.
