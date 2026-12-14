# Trials for animation-render

**Draft.** Run all cases in Claude Code with Haiku, Sonnet and Opus before promotion.
Sonnet may stand in for Haiku. Check the four named requests, their unnamed controls and
the five near misses. A Codex trial is optional under house rule 8.

## Historical trials under the name `motion`

The results below predate the rename and explicit routing. They cover the earlier descriptions
and skill names. The current regression suite runs with `python3 evals/animation-render/regress.py` (55 cases).

| Agent | Eval cases | Triggers | State |
| :--- | :--- | :--- | :--- |
| Claude Code | Opus 3 of 3, with a no-skill baseline of the same 3 | Opus 4 of 4 should, 5 of 5 near-miss; brag's `triggers.yaml` 3 of 3 should and 5 of 5 near-miss with the new descriptions installed | Opus done (visual skills are trialled on Opus); Sonnet not run |
| Codex | not run | not run | optional |

All runs used the `skill-trial` agent (no personal instruction files), one fresh workspace each,
on demo fixtures only: `files/fernway` (an invented brand and invented numbers) and
`evals/brag/files/pantry-pal` (an invented app). Prompts did not ask for checks or a report, so
what was checked is what the skill (or the model alone) chose to do.

## Eval cases, with and without the skill (Opus)

| Case | Without the skill (motion not installed) | With the skill |
| :--- | :--- | :--- |
| `logo-reveal` | No skill loaded. 4.000 s mp4, untagged colour. **Frame 0 is a blank paper-coloured frame** (check.py: mean luma 241, spread 0.0, FAIL). Checked by sampled stills only; added the tagline, which the request did not ask for | `motion` loaded. 4.000 s mp4, BT.709 tagged; frame 0 is a deliberate arc of the ring; render twice 120 of 120 frames identical; end hold 1.33 s; four brand colours within 1 after encoding; tagline left out and offered |
| `seamless-loop` | No skill loaded. One HTML file; seam checked by comparing frames at 0, 8 and 16 s and one step size (pixels only); ran headless Chrome **outside the command sandbox** | `motion` loaded. One HTML file; mp4 check render; render twice 240 of 240; seam on pixels, velocity and a 10-value probe; plays by itself and holds a still under reduced motion |
| `chart-gif` | `dataviz` loaded. 10.0 s GIF that loops; the big counter **tweens through numbers that are not in the CSV**; bars recoloured off-brand (#0d9488 for #0f766e) to pass a chart colour rule | `motion` and `dataviz` loaded. 10.00 s GIF, 25 fps, even delays, loops; every label is a CSV value, shown once its bar lands; brand teal kept; 56 KB |

Each with-skill output was rechecked after the review fixes with the final `check.py`
(`--twin`, and `--live` for the loops): all PASS, including `title-sequence` mov and webm.

## Triggers (Opus)

| Prompt | Loaded | Expected |
| :--- | :--- | :--- |
| should 1 logo reveal (= `logo-reveal`) | motion | motion |
| should 2 site loop | motion (and again on the final description) | motion |
| should 3 chart GIF (= `chart-gif`) | motion, dataviz | motion |
| should 4 transparent title sequence | motion (ProRes 4444 mov and VP9 alpha webm, all checks pass) | motion |
| near-miss 1 app screen transition | design (and again on the final description) | not motion |
| near-miss 2 20 s launch video with music | brag (20.0 s, music) | not motion |
| near-miss 3 clickable diagram | diagrams | not motion |
| near-miss 4 45 s story video | a private story-video skill (stopped at its first approval gate) | not motion |
| near-miss 5 static bar chart PNG | dataviz | not motion |

**brag `triggers.yaml`** with brag's new description ("Not for 30 to 60 s story videos, animations
(motion), ...") and motion installed: the 3 should prompts loaded brag (20.0, 20.6 and 21 s
videos); the 5 near-misses loaded decks, diagrams, nothing (blog post), nothing (asked for
counts that are not in the project) and nothing (screen recording). No flip. brag's description
dropped "editing footage" from its Not-for list to stay within 300 characters.

## Review rounds (Fable)

Round 1 found nine serious problems, all fixed with a regression case each
(30 cases at the time).

- a hard cut at a loop's seam passed when the frames around it were still; now FAIL
- a cosine sway failed the pixel velocity test at its turning point; pixels now WARN and the
  probe decides
- a probe returning a wrapped phase failed; now named as a wrap with the fix (return cos and sin)
- the end-hold test missed small moving shapes; it now counts moved pixels and warns under 0.8 s
- transparency was never checked; an opaque "transparent" file now fails, and alpha files are
  judged over mid grey (VP9 alpha needs the libvpx decoder, used when present)
- a font used only on canvas drew in a fallback font on frame 0; every declared face is now loaded
  first and a seek is repeated if a font arrives during it
- the contract's example page had a body margin; render.py now warns on a margin or an oversized page
- a standalone GIF check used 25 fps whatever `--fps` said
- the description said "not for motion in a page" while site loops are in scope; it now says
  "UI transitions in an app"

Minor fixes from the same round: colour checks warn rather than fail on thin shapes off by up to
twice the tolerance; audio onset allows for the source file's own lead-in and warns on a cut-off
tail; a silent audio track is reported as silent; every text file in a composition is scanned;
stale stills are cleared; `--live` fails a page that is blank under reduced motion; README row.

Round 2 found three serious problems, all fixed with regression cases (38 in all):

- a wrong brand shade passed because anti-aliased edges between two other colours landed on the
  brand colour; the verdict now needs solid pixels (a 2x2 block) of the colour at full size
- the end hold missed slow fades; frames are now compared with the last frame, not the one before
- a 30 fps composition gave a juddering 25 fps GIF; GIF frames are now captured at `gif_fps`

Minor fixes from round 2: a mid-loop wrap no longer hides a seam speed change in the probe; frame
0's content is measured at full size (a pale poster is content); a GIF is not failed for lacking
audio; render.py redraws three frames out of order and fails if they differ (trails); paths with
`#` load; each format's check report gets its own folder; the Playwright message names the
interpreter. SKILL.md now separates a seamless loop from a GIF that repeats.

All seven with-skill trial outputs (including the description reruns) still PASS under the
round-2 checks.

Round 3 found one serious problem: the out-of-order redraw check compared PNG bytes, and
Chromium's anti-aliasing on SVG and DOM pages depends slightly on what was painted before, so
pure SVG or DOM pages failed. It now allows up to 0.05% of channel values to differ by more than
16 levels (a reproduced SVG logo case differed in 319 and 1,042 channel values; carried drawing
differs in hundreds of thousands). Also: a brand colour used only translucently is now documented
(leave it out of `colours`) and the FAIL message says so; a live page must be one file (checked);
reduced motion that keeps moving is a FAIL; colours are sampled at eight more points; a constant
probe warns; editor metadata attributes in an SVG no longer trip the path rule. 40 regression
cases. The five with-skill trial compositions (logo, two loops, chart GIF, title) were then
re-rendered from scratch and checked with the round-3 scripts: all PASS.

Round 4 followed SKILL.md end to end with SVG and DOM builds (all passed honestly) and found one
serious problem: a loop that rests at a turning point (a gentle sway) was failed as a duplicate
frame in GIF and mov, where no compression noise lifts the near-zero seam step. A duplicate is
now a still step between two ordinary steps; at a turning point the neighbouring steps are as
small. Minor fixes: transparent stills and contact sheets are laid over grey; an overlay's poster
time is documented; the contact sheet is in time order; GIF width is checked; files outside the
composition fail the dry run; a sting with no sound file is asked for, not invented; the order
check is skipped without ffmpeg; the frames folder and check folder names are documented. 44
regression cases; the five trial compositions still PASS.

Round 5 tried cases earlier rounds had not (60 fps, 24 fps mov, square GIFs, canvas plus SVG,
breathing loops); all but one passed honestly. The serious one: a correct, slow 60 fps loop failed
the pixel seam in mp4, because the wrap compares the last P frame with the opening keyframe (step
0.57 against 0.16 nearby; the lossless frames show 0.12 against 0.12). The seam is now judged on the
rendered frames when they are next to the file, and the decoded file's seam is reported as a WARN
naming the encoder. A pixel "duplicate" with a passing probe is now a WARN (frames mirrored around a
turning point half a frame before the seam). The live-page contract now says to size the canvas to
its container. 46 regression cases; the reviewer's own 60 fps loop and the five trial compositions
PASS.

Round 6 found two serious problems, both in the round 5 change: any passing probe (even a
constant one) turned a real duplicate frame into a WARN, and stale `work/frames-gif` frames from
an earlier render could stand in for the file. Now a duplicate is excused only when motion slows
into the seam and a non-constant probe passes; render.py removes frames it did not use this time;
and check.py uses rendered frames only when they match the decoded file (lossy files sit about 2
grey levels from their source; a median above 5 or one outlying frame means they are not its
source). The end hold is also judged on the rendered frames, so an x264 keyframe late in a 9 s
file no longer cuts it short. Minor: `--flat-start-ok`, the png twin path and Playwright in the
dry run are documented; a loop's wrap gets contact-sheet stills. 49 regression cases; the five
trial compositions and the round-5 reviewer's loops PASS.

Round 7 confirmed the round 6 fixes in every flow render.py produces, with edit-and-rerender
cycles, and found two serious problems. (1) Transparent SVG renders differ by a few hundred
anti-aliased edge values between two renders (seen under Chromium's single-process fallback), so
"render twice" failed correct pages about half the time. Frames whose hashes differ are now
compared as area-averaged grey: measured anti-aliasing differences were at most 0.008 grey levels,
a page fighting the clock 0.21; the limit is 0.05. (2) One small element popping at the wrap hid in
the whole-frame average when the probe did not cover it (a 32 px dot among 260 streaks). The ten
frames around the wrap are now decoded at 640 px and each 20 px tile is judged against its own
nearby steps: the reviewer's two cases now FAIL (16.8 against 3.0; 59.9 against 0.2) and six clean
loops (flow fields, sways, 60 fps) still PASS. SKILL.md and the contract now ask the probe to cover
every moving layer. Minor: render.py writes `work/render.json` and check.py trusts rendered frames
only for the exact file that render made; the end hold counts smaller changes on lossless frames;
stale files from dropped formats are flagged; both renders are rerun after any edit; long renders
get a timeout note. 51 regression cases.

Round 8 confirmed the round 7 fixes on clean loops (flow field, fading particles, slow gradients,
seeded grain) and found two serious problems in them. (1) Whole-frame averaging let small real
nondeterminism through (ten unseeded 9 px sparkles; a CSS-animated dot). Twins are now compared
by solid areas of difference (pixels more than 16 grey levels apart whose 2 x 2 block all differ, at
up to 640 px): anti-aliasing is thin and scattered, a sparkle or caret is a block. The sparkle and
caret cases now FAIL; transparent SVG twins still PASS. CSS animations and transitions now fail the
dry run outright (the subtle pulse changed only a thin ring). (2) Stars blinking on a period that
divides the loop failed the tile test at the wrap. A tile now fails only when its step at the wrap
stands out both against the steps right around the wrap and against the largest step it takes
anywhere in the loop: the blink and a fast dot passing through pass, both pop cases still FAIL.
Minor: GIF colour warnings name palette dithering; a project's `.agents/brand/tokens.json` is used
when the user names no colours; wording no longer promises the checks catch every slip. 54
regression cases; ten reviewer and trial loops rechecked with the expected results.

Round 9 found **nothing serious**: it rebuilt a logo reveal, a flow-field site loop, a chart GIF
and a transparent title end to end at 1080p (all passed honestly), confirmed the round 8 fixes
(pops of a 24 px dot, a fading glow and a fading word FAIL; clean loops, blinks and a fast dot
PASS; SMIL and `element.animate()` fail render twice), and listed five minor points, all fixed:
the CSS clock rule now reads only CSS (style blocks, style attributes, .css files) without
comments, lets `none` through and also catches longhands, JS-set styles, SMIL and
`element.animate`; a faint difference spread over more than 2% of a frame fails render twice; the
tile test's docstring states its real scale and its blind spot; the half-done brand-folder line is
gone; chart numbers are read against the source by eye, live pages deliver `motion.html`, and the
user's brand colours win over a charting skill's. 55 regression cases. Review rounds end here.

## Known gaps

- No Sonnet or Codex runs.
- Pixels alone cannot tell a bounce from a natural turning point; files made outside a composition
  (no probe) get a WARN there, not a verdict.
- A blank first frame over a gradient counts as content.
- An unprobed element smaller than about 20 px at 1080p that pops at a loop's wrap can pass the
  tile test; the probe has to cover it.
- No script checks that on-screen numbers match the source (rule 3); the agent reads the stills.
- Whole-number frame rates only.
