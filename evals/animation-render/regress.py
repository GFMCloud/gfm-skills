#!/usr/bin/env python3
"""Regression cases for skills/animation-render/scripts (render.py, check.py), on made-up compositions.

Each case builds a tiny composition in a temporary folder, renders it, runs a check and asserts the
result: negative controls that must FAIL or WARN, and fine inputs that must not. Not covered by a
case: colour tags on an untagged file, audio length mismatch, the last-frame warning, and the
font-loading fix in render.py (it needs a font file). Needs ffmpeg, ffprobe and Playwright with
Chromium; downloads nothing.

  python3 evals/animation-render/regress.py            all cases
  python3 evals/animation-render/regress.py seam       cases whose name contains 'seam'
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "skills", "animation-render", "scripts")
PY = sys.executable

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:%(bg)s}canvas{display:block}</style></head><body>
<canvas id="c" width="%(w)d" height="%(h)d"></canvas><script>
const c = document.getElementById('c'), g = c.getContext('2d'), T = %(T)s;
function pos(t) { %(pos)s }
function draw(t) {
  g.clearRect(0, 0, %(w)d, %(h)d); g.fillStyle = '%(bg)s'; g.fillRect(0, 0, %(w)d, %(h)d);
  const p = pos(t); g.fillStyle = '%(fg)s'; g.beginPath(); g.arc(p[0], p[1], 24, 0, 6.2832); g.fill();
}
window.seek = t => draw(t);
window.probe = t => pos(t);
%(extra)s
draw(0);
</script></body></html>"""

CIRCLE = "const a = 2 * Math.PI * t / T; return [160 + 100 * Math.cos(a), 90 + 50 * Math.sin(a)];"
BOUNCE = "const u = (t %% T) / T; return [60 + 800 * u * (1 - u), 90];".replace("%%", "%")
LIVE = "if (!window.MOTION_RENDER && !matchMedia('(prefers-reduced-motion: reduce)').matches) {" \
       " const go = now => { draw((now / 1000) % T); requestAnimationFrame(go); }; requestAnimationFrame(go); }"


def make(folder, cfg=None, pos=CIRCLE, T=None, bg="#101820", fg="#0f766e", extra=""):
    comp = os.path.join(folder, "composition")
    os.makedirs(comp, exist_ok=True)
    base = {"width": 320, "height": 180, "fps": 10, "duration": 2, "loop": True, "formats": ["mp4"],
            "beats": [{"at": 0, "show": "dot at the right"}, {"at": 1, "show": "dot at the left"}],
            "colours": [fg]}
    base.update(cfg or {})
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump(base, f)
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(PAGE % {"w": base["width"], "h": base["height"], "T": T or base["duration"], "pos": pos,
                        "bg": bg, "fg": fg, "extra": extra})
    return comp


def sh(*args):
    r = subprocess.run([PY] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def render(comp, out=None, ok=True):
    args = [os.path.join(SCRIPTS, "render.py"), comp] + (["--out-dir", out] if out else [])
    code, out_text = sh(*args)
    if ok:
        assert code == 0, "render failed:\n" + out_text
    else:
        assert code == 1 and "drawn out of order differ" in out_text, "expected the order check to fail:\n" + out_text
    return out_text


def check(path, comp, *extra):
    return sh(os.path.join(SCRIPTS, "check.py"), path, "--composition", comp, *extra)


def line(text, name):
    return [ln for ln in text.splitlines() if f" {name}:" in ln]


def expect(text, name, level):
    got = line(text, name)
    assert got and all(ln.startswith(level) for ln in got), f"expected {level} on '{name}', got {got}\n{text}"


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def seam_good_loop_passes(d):
    comp = make(d)
    render(comp)
    render(comp, os.path.join(d, "work", "twin"))
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--twin", os.path.join(d, "work", "twin", "motion.mp4"))
    for n in ("loop seam (pixels)", "loop seam (velocity)", "loop seam (positions)", "loop seam (velocity, probe)",
              "render twice", "duration", "first frame", "colour tags", "brand colour"):
        expect(out, n, "PASS")
    assert code == 0 and "RESULT: PASS" in out, out


@case
def seam_eased_loop_passes(d):
    # speed varies through the period (a periodic ease), but the seam is smooth: no false alarm
    pos = "const a = 2 * Math.PI * t / T, b = a + 0.8 * Math.sin(a); return [160 + 110 * Math.cos(b), 90 + 55 * Math.sin(2 * b) / 2];"
    for fps, dur in ((10, 2), (30, 3)):
        comp = make(os.path.join(d, f"{fps}"), cfg={"fps": fps, "duration": dur}, pos=pos)
        render(comp)
        code, out = check(os.path.join(d, f"{fps}", "motion.mp4"), comp)
        for n in ("loop seam (pixels)", "loop seam (velocity)", "loop seam (positions)", "loop seam (velocity, probe)"):
            expect(out, n, "PASS")


@case
def seam_bounce_fails_velocity_not_positions(d):
    # positions return to the start, so a pixel diff of last against first looks fine; velocity flips
    comp = make(d, pos=BOUNCE)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (pixels)", "PASS")
    expect(out, "loop seam (positions)", "PASS")
    expect(out, "loop seam (velocity)", "WARN")        # pixels cannot tell a bounce from a turning point
    expect(out, "loop seam (velocity, probe)", "FAIL")  # the probe can
    assert code == 1


@case
def seam_sway_turning_point_passes(d):
    # a cosine sway starts at its turning point: pixels see motion turn, the probe sees smooth speed
    comp = make(d, pos="return [160 + 100 * Math.cos(2 * Math.PI * t / T), 90];")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (velocity, probe)", "PASS")
    expect(out, "loop seam (positions)", "PASS")
    assert "FAIL" not in out and code == 0, out


@case
def seam_wrapped_phase_fails_cos_sin_passes(d):
    pos = "return [40 + 240 * ((t / T) % 1), 90];"
    comp = make(d, pos=pos)
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("window.probe = t => pos(t);", "window.probe = t => [(t / T) % 1];"))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    assert any("wrap around" in ln for ln in line(out, "loop seam (probe)")), out
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("window.probe = t => pos(t);",
                             "window.probe = t => [Math.cos(2 * Math.PI * t / T), Math.sin(2 * Math.PI * t / T)];"))
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (positions)", "PASS")
    expect(out, "loop seam (velocity, probe)", "PASS")


@case
def seam_hard_cut_after_rest_fails(d):
    # rests at both ends, then cuts from the right edge back to the left: little motion near the seam
    pos = "const u = Math.min(1, Math.max(0, (t - 0.6) / 0.8)); return [40 + 240 * u * u * (3 - 2 * u), 90];"
    comp = make(d, pos=pos)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (pixels)", "FAIL")
    assert code == 1


@case
def seam_missing_probe_fails(d):
    comp = make(d)
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("window.probe = t => pos(t);", ""))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (probe)", "FAIL")


@case
def seam_duplicate_frame_fails(d):
    # the animation's period is one frame short of the file's, so the last frame repeats the first
    comp = make(d, T="1.9")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (pixels)", "FAIL")
    expect(out, "loop seam (positions)", "FAIL")
    assert code == 1


@case
def seam_jump_fails(d):
    comp = make(d, T="2.6")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (pixels)", "FAIL")
    assert code == 1


@case
def twin_random_fails(d):
    pos = "return [160 + 100 * Math.cos(2 * Math.PI * t / T) + Math.random() * 30, 90];"
    comp = make(d, pos=pos)
    render(comp, ok=False)
    render(comp, os.path.join(d, "work", "twin"), ok=False)
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--twin", os.path.join(d, "work", "twin", "motion.mp4"))
    expect(out, "render twice", "FAIL")
    assert code == 1


@case
def colour_missing_fails(d):
    comp = make(d, cfg={"colours": ["#e11d48"]})
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "brand colour", "FAIL")


@case
def colour_survives_gif_palette(d):
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 10})
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    expect(out, "brand colour", "PASS")
    expect(out, "gif loop", "PASS")
    expect(out, "gif timing", "PASS")


@case
def gif_plays_once_fails_when_loop_wanted(d):
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 10, "gif_loop": False})
    render(comp)
    with open(os.path.join(comp, "motion.json")) as f:
        cfg = json.load(f)
    cfg["gif_loop"] = True
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump(cfg, f)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    expect(out, "gif loop", "FAIL")


@case
def flat_first_frame_fails_unless_allowed(d):
    pos = "return t < 0.15 ? [-100, -100] : [160, 90];"
    comp = make(d, cfg={"loop": False, "duration": 1.5, "beats": [{"at": 0, "show": "black"},
                                                                   {"at": 0.2, "show": "dot"}]}, pos=pos)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "first frame", "FAIL")
    expect(out, "end hold", "PASS")
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--flat-start-ok")
    expect(out, "first frame", "INFO")


@case
def end_hold_sees_a_small_moving_dot(d):
    # a small dot drifting slowly until the last frame: the end is not a hold
    pos = "return [100 + 30 * (t / T), 90];"
    comp = make(d, cfg={"loop": False}, pos=pos)
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("g.arc(p[0], p[1], 24,", "g.arc(p[0], p[1], 5,"))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "end hold", "WARN")


@case
def end_hold_short_warns(d):
    pos = "return [40 + 240 * (t / T), 90];"
    comp = make(d, cfg={"loop": False}, pos=pos)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "end hold", "WARN")


@case
def duration_mismatch_fails(d):
    comp = make(d)
    render(comp)
    code, out = sh(os.path.join(SCRIPTS, "check.py"), os.path.join(d, "motion.mp4"), "--fps", "10", "--duration", "3")
    expect(out, "duration", "FAIL")


@case
def dry_run_refuses_remote_and_uneven_loop(d):
    comp = make(d, cfg={"duration": 2.05})
    with open(os.path.join(comp, "index.html"), "a") as f:
        f.write('<img src="https://example.com/logo.png">')
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert code == 1 and "loads something remote" in out and "not a whole number of frames" in out, out


@case
def dry_run_refuses_missing_beats_and_alpha_mp4(d):
    comp = make(d, cfg={"beats": [], "transparent": True})
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert code == 1 and "'beats' must list" in out and "no alpha channel" in out, out


@case
def transparent_but_opaque_fails(d):
    comp = make(d, cfg={"formats": ["webm"], "transparent": True, "loop": False})  # page still paints its background
    render(comp)
    code, out = check(os.path.join(d, "motion.webm"), comp)
    expect(out, "transparency", "FAIL")


@case
def transparent_dark_content_is_not_flat(d):
    # black text-like content on a transparent frame: real content, and its motion is seen
    pos = "return [40 + 240 * Math.min(1, t / 1.5), 90];"
    comp = make(d, cfg={"formats": ["webm"], "transparent": True, "loop": False, "colours": ["#000000"]},
                pos=pos, bg="transparent", fg="#000000")
    render(comp)
    code, out = check(os.path.join(d, "motion.webm"), comp)
    expect(out, "transparency", "PASS")
    expect(out, "first frame", "PASS")
    assert any("0.5" in ln for ln in line(out, "end hold")), out  # moves until 1.5 s of 2 s


@case
def body_margin_warns(d):
    comp = make(d)
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("html,body{margin:0;", "html,body{"))
    out = render(comp)
    assert "body margin is" in out, out


@case
def gif_standalone_uses_given_fps(d):
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 10, "loop": False},
                pos="return [40 + 240 * Math.min(1, t / 1), 90];")
    render(comp)
    code, out = sh(os.path.join(SCRIPTS, "check.py"), os.path.join(d, "motion.gif"), "--fps", "10", "--duration", "2")
    assert any("1.00 s are still" in ln or "1.10 s are still" in ln for ln in line(out, "end hold")), out


@case
def gif_uneven_delays_warn(d):
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 30, "fps": 30})
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert "does not divide 100" in out, out
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    expect(out, "gif timing", "WARN")


@case
def size_mismatch_fails(d):
    comp = make(d)
    render(comp)
    with open(os.path.join(comp, "motion.json")) as f:
        cfg = json.load(f)
    cfg["width"] = 640
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump(cfg, f)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "size", "FAIL")


@case
def remote_fetch_in_a_script_file_is_seen(d):
    comp = make(d)
    with open(os.path.join(comp, "main.js"), "w") as f:
        f.write("fetch('https://example.com/data.json');\n")
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert code == 1 and "main.js:1: loads something remote" in out, out


@case
def silent_audio_track_is_reported(d):
    comp = make(d, cfg={"loop": False})
    render(comp)
    out_mp4 = os.path.join(d, "silent.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(d, "motion.mp4"), "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "copy", "-c:a", "aac", out_mp4], check=True)
    code, out = check(out_mp4, comp)
    assert any("silent" in ln for ln in line(out, "audio")), out
    assert not line(out, "audio onset"), out


@case
def transparent_webm_keeps_alpha(d):
    comp = make(d, cfg={"formats": ["webm", "mov"], "transparent": True}, bg="transparent")
    render(comp)
    for ext in ("webm", "mov"):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                            "stream=pix_fmt:stream_tags=alpha_mode", "-of", "csv=p=0", os.path.join(d, f"motion.{ext}")],
                           capture_output=True, text=True)
        assert "yuva" in r.stdout or "1" in r.stdout, f"{ext}: no alpha ({r.stdout.strip()})"


@case
def audio_onset_and_length(d):
    wav = os.path.join(d, "composition", "assets")
    comp = make(d, cfg={"loop": False, "audio": {"file": "assets/tone.wav", "at": 0.5, "volume": 0.5}})
    os.makedirs(wav, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=0.4",
                    os.path.join(wav, "tone.wav")], check=True)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "audio length", "PASS")
    expect(out, "audio onset", "PASS")
    with open(os.path.join(comp, "motion.json")) as f:
        cfg = json.load(f)
    cfg["audio"]["at"] = 1.0  # the plan now says 1.0 s; the file still sounds at 0.5 s
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump(cfg, f)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "audio onset", "FAIL")


@case
def live_page_plays_and_respects_reduced_motion(d):
    comp = make(d, extra=LIVE)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--live")
    expect(out, "live playback", "PASS")
    expect(out, "reduced motion", "PASS")
    # blank under reduced motion: holds still, but shows nothing
    comp4 = make(os.path.join(d, "blank"), extra=LIVE, bg="rgba(0,0,0,0)")
    with open(os.path.join(comp4, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp4, "index.html"), "w") as f:
        f.write(html.replace("\ndraw(0);\n", "\nif (!matchMedia('(prefers-reduced-motion: reduce)').matches) draw(0);\n"))
    code, out = check(os.path.join(d, "motion.mp4"), comp4, "--live")
    expect(out, "reduced motion", "FAIL")
    # the same live page without the MOTION_RENDER guard: its own clock fights seek(t) during the render
    unguarded = LIVE.replace("!window.MOTION_RENDER && ", "")
    comp3 = make(os.path.join(d, "unguarded"), extra=unguarded)
    render(comp3, ok=False)
    # Two real browser clocks can start close enough to produce only edge differences.
    # Start the second playback clock half a cycle later. Both pages still use the same seek(t).
    shifted = unguarded.replace("now / 1000", "now / 1000 + T / 2")
    make(os.path.join(d, "unguarded"), extra=shifted)
    render(comp3, os.path.join(d, "unguarded", "work", "twin"), ok=False)
    code, out = check(os.path.join(d, "unguarded", "motion.mp4"), comp3, "--twin",
                      os.path.join(d, "unguarded", "work", "twin", "motion.mp4"))
    expect(out, "render twice", "FAIL")
    comp2 = make(os.path.join(d, "static"))
    code, out = check(os.path.join(d, "motion.mp4"), comp2, "--live")
    expect(out, "live playback", "FAIL")


@case
def colour_wrong_shade_on_edges_fails(d):
    # a lighter teal on ink: its anti-aliased edges pass through the brand teal, but no area is brand teal
    comp = make(d, cfg={"colours": ["#0f766e"]}, bg="#102a2a", fg="#14b8a6")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "brand colour", "FAIL")


@case
def end_hold_sees_a_slow_fade(d):
    comp = make(d, cfg={"loop": False})
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("const p = pos(t); g.fillStyle", "const p = [160, 90]; g.globalAlpha = 0.1 + 0.9 * t / T; g.fillStyle")
                    .replace("g.fill();\n", "g.fill(); g.globalAlpha = 1;\n"))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "end hold", "WARN")


@case
def gif_from_30fps_moves_evenly(d):
    comp = make(d, cfg={"fps": 30, "formats": ["gif"], "loop": False},
                pos="return [40 + 240 * t / T, 90];")
    render(comp)
    sys.path.insert(0, SCRIPTS)
    import check as chk
    frames = chk.decode(os.path.join(d, "motion.gif"), 25, 320, 180, "gray")
    xs = []
    for fr in frames:
        pts = [i % 320 for i, v in enumerate(fr) if v > 60]
        xs.append(sum(pts) / float(len(pts)))
    steps = [round(b - a, 1) for a, b in zip(xs, xs[1:])]
    assert max(steps) - min(steps) < 1.5, f"uneven steps {steps}"


@case
def probe_mid_loop_wrap_does_not_hide_a_seam(d):
    comp = make(d, pos="const u = t / T; return [(320 * u * u + 160) % 320, 90];")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (velocity, probe)", "FAIL")


@case
def pale_first_frame_is_content(d):
    comp = make(d, cfg={"loop": False}, bg="#f6f1e7", fg="#ece6da", pos="return [160, 90];")
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "first frame", "PASS")


@case
def gif_beside_audio_is_not_failed_for_silence(d):
    comp = make(d, cfg={"loop": False, "formats": ["mp4", "gif"], "gif_fps": 10,
                        "audio": {"file": "assets/tone.wav", "at": 0.5}})
    os.makedirs(os.path.join(comp, "assets"), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=0.4",
                    os.path.join(comp, "assets", "tone.wav")], check=True)
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    assert not line(out, "audio"), out


@case
def order_check_catches_trails(d):
    comp = make(d, cfg={"loop": False}, pos="return [40 + 240 * t / T, 90];")
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        # the classic trail: fade the previous frame instead of clearing it
        f.write(html.replace("g.clearRect(0, 0, 320, 180); g.fillStyle = '#101820'; g.fillRect(0, 0, 320, 180);",
                             "g.fillStyle = 'rgba(16,24,32,0.3)'; g.fillRect(0, 0, 320, 180);"))
    render(comp, ok=False)


@case
def path_with_hash_and_space_renders(d):
    comp = make(os.path.join(d, "a #1 b"))
    render(comp)
    code, out = check(os.path.join(d, "a #1 b", "motion.mp4"), comp)
    assert code == 0, out
    assert os.path.isdir(os.path.join(d, "a #1 b", "work", "check-mp4")), "per-format check folder missing"


SVG_REVEAL = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:#f6f1e7;overflow:hidden}
#t{position:absolute;left:330px;top:150px;font:52px Georgia,serif;color:#102a2a}</style></head><body>
<svg width="960" height="540" viewBox="0 0 960 540">
  <circle id="ring" cx="240" cy="200" r="70" fill="none" stroke="#0f766e" stroke-width="14"
          pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" transform="rotate(-90 240 200)"/>
  <path id="leaf" d="M240 250 C 212 218, 212 176, 240 146 C 268 176, 268 218, 240 250 Z" fill="#0f766e" opacity="0"/>
  <circle id="dot" cx="292" cy="146" r="12" fill="#f59e0b" opacity="0"/>
</svg><div id="t">Fernway</div><script>
const ease = u => { u = Math.min(1, Math.max(0, u)); return 1 - Math.pow(1 - u, 3); };
window.seek = t => {
  document.getElementById('ring').setAttribute('stroke-dashoffset', 1 - ease(t / 1.4));
  const l = ease((t - 0.8) / 0.8);
  document.getElementById('leaf').setAttribute('opacity', l);
  document.getElementById('leaf').setAttribute('transform', `translate(0 ${(1 - l) * 20})`);
  document.getElementById('dot').setAttribute('opacity', ease((t - 1.4) / 0.5));
  const n = ease((t - 1.6) / 0.9), el = document.getElementById('t');
  el.style.opacity = n; el.style.transform = `translateY(${(1 - n) * 24}px)`;
};
seek(0);
</script></body></html>"""


@case
def svg_and_dom_reveal_passes_order_check(d):
    # a pure SVG + DOM text page: repaint anti-aliasing may differ slightly; that is not carried state
    comp = os.path.join(d, "composition")
    os.makedirs(comp)
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(SVG_REVEAL)
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump({"width": 960, "height": 540, "fps": 30, "duration": 4, "formats": ["mp4"], "poster": 3.5,
                   "beats": [{"at": 0, "show": "start of the ring"}, {"at": 1.6, "show": "mark done"},
                             {"at": 3.0, "show": "logo and name settled"}],
                   "colours": ["#0f766e", "#f59e0b", "#f6f1e7"]}, f)
    render(comp)
    render(comp, os.path.join(d, "work", "twin"))
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--twin", os.path.join(d, "work", "twin", "motion.mp4"),
                      "--flat-start-ok")
    assert code == 0, out


@case
def live_page_with_outside_file_fails(d):
    comp = make(d, extra=LIVE)
    with open(os.path.join(comp, "index.html"), "a") as f:
        f.write('<link rel="stylesheet" href="extra.css">')
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--live")
    expect(out, "live page is one file", "FAIL")


@case
def seam_rest_at_turning_point_passes_in_gif_and_mov(d):
    # a gentle sway that rests at the seam: lossless formats decode a near-zero seam step there
    pos = "return [160 + 30 * (1 - Math.cos(2 * Math.PI * t / T)) / 2, 90];"
    for fmt, extra in (("gif", {"gif_fps": 10}), ("mov", {})):
        comp = make(os.path.join(d, fmt), cfg=dict({"formats": [fmt], "duration": 6, "fps": 10}, **extra), pos=pos)
        render(comp)
        code, out = check(os.path.join(d, fmt, f"motion.{fmt}"), comp)
        assert not any(ln.startswith("FAIL") for ln in line(out, "loop seam (pixels)")), fmt + "\n" + out


@case
def seam_duplicate_frame_fails_in_gif(d):
    comp = make(d, T="1.9", cfg={"formats": ["gif"], "gif_fps": 10})
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    expect(out, "loop seam (pixels)", "FAIL")


@case
def file_outside_the_composition_fails(d):
    comp = make(d)
    with open(os.path.join(comp, "index.html"), "a") as f:
        f.write('<img src="../logo.svg">')
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert code == 1 and "outside the composition" in out, out


@case
def transparent_stills_are_on_grey(d):
    comp = make(d, cfg={"formats": ["webm"], "transparent": True, "loop": False}, bg="transparent", fg="#ffffff",
                pos="return [160, 90];")
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--stills", "0.5")
    assert code == 0, out
    import glob as g
    still = g.glob(os.path.join(d, "work", "stills", "still_*.png"))[0]
    sys.path.insert(0, SCRIPTS)
    import render as rnd
    px = rnd.raw_rgba(still)
    assert min(px[3::4]) == 255 and abs(px[0] - 128) <= 4, "still is not laid over grey"


GLOWS = """<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#f6f1e7}
canvas{display:block}</style></head><body><canvas id="c" width="640" height="360"></canvas><script>
const T = 4, c = document.getElementById('c'), g = c.getContext('2d');
let s = 7; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
const grain = Array.from({length: 3000}, () => [rnd() * 640, rnd() * 360, rnd()]);
const glows = [[200, 150, '15,118,110', 0], [430, 210, '245,158,11', 2], [320, 120, '16,42,42', 4]];
function pos(t) { const a = 2 * Math.PI * t / T;
  return glows.map(([x, y, , ph]) => [x + 40 * Math.cos(a + ph), y + 30 * Math.sin(a + ph)]); }
function draw(t) {
  g.clearRect(0, 0, 640, 360); g.fillStyle = '#f6f1e7'; g.fillRect(0, 0, 640, 360);
  pos(t).forEach(([x, y], i) => { const r = g.createRadialGradient(x, y, 0, x, y, 220);
    r.addColorStop(0, `rgba(${glows[i][2]},0.35)`); r.addColorStop(1, `rgba(${glows[i][2]},0)`);
    g.fillStyle = r; g.fillRect(0, 0, 640, 360); });
  for (const [x, y, v] of grain) { g.fillStyle = `rgba(16,42,42,${0.05 + 0.08 * v})`; g.fillRect(x, y, 1, 1); }
}
window.seek = t => draw(t);
window.probe = t => pos(t);
draw(0);
</script></body></html>"""


@case
def seam_slow_60fps_loop_is_judged_on_rendered_frames(d):
    # slow soft glows over fine grain at 60 fps: in the mp4 the keyframe at the wrap is a bigger
    # step than a frame of motion; the animation itself is seamless
    comp = os.path.join(d, "composition")
    os.makedirs(comp)
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(GLOWS)
    with open(os.path.join(comp, "motion.json"), "w") as f:
        json.dump({"width": 640, "height": 360, "fps": 60, "duration": 4, "loop": True, "formats": ["mp4"],
                   "beats": [{"at": 0, "show": "glows"}], "colours": ["#f6f1e7"]}, f)
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (pixels)", "PASS")
    assert code == 0, out
    expect(out, "loop seam (pixels, decoded)", "WARN")  # the keyframe pulse is reported, not failed


@case
def seam_mirrored_turning_point_is_not_a_duplicate(d):
    # the turning point sits half a frame before the seam: last and first frames are mirror-equal
    pos = "const a = 2 * Math.PI * t / T + Math.PI / 40; return [160 + 60 * Math.cos(a), 90];"
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 10, "duration": 2}, pos=pos)
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    assert not [ln for ln in out.splitlines() if ln.startswith("FAIL") and "seam" in ln], out


@case
def seam_off_by_one_drift_fails_even_with_probe(d):
    # the classic off-by-one: the page runs a frame slow, its probe uses the true period and passes
    comp = make(d, cfg={"formats": ["gif"], "gif_fps": 10}, pos="return [40 + 240 * ((t / T) % 1), 90];")
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    html = html.replace("window.seek = t => draw(t);", "window.seek = t => draw(t * 20 / 19);")
    html = html.replace("window.probe = t => pos(t);",
                        "window.probe = t => [Math.cos(2 * Math.PI * t / T), Math.sin(2 * Math.PI * t / T)];")
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html)
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    assert code == 1 and any(ln.startswith("FAIL") for ln in line(out, "loop seam (pixels)")), out


@case
def stale_gif_frames_are_not_trusted(d):
    good = make(d, cfg={"formats": ["gif"], "fps": 20, "gif_fps": 10})
    render(good)
    assert os.path.isdir(os.path.join(d, "work", "frames-gif"))
    # the same composition now renders the GIF at its own rate and adds a jump at the wrap
    with open(os.path.join(good, "motion.json")) as f:
        cfg = json.load(f)
    cfg["fps"] = 10
    with open(os.path.join(good, "motion.json"), "w") as f:
        json.dump(cfg, f)
    with open(os.path.join(good, "index.html")) as f:
        html = f.read()
    with open(os.path.join(good, "index.html"), "w") as f:
        f.write(html.replace("g.fill();\n", "g.fill(); g.fillStyle = '#f59e0b'; g.fillRect(200 * (t / T), 10, 70, 70);\n"))
    render(good)
    assert not os.path.isdir(os.path.join(d, "work", "frames-gif")), "stale frames-gif left behind"
    code, out = check(os.path.join(d, "motion.gif"), good)
    assert code == 1, out
    # even if old frames are put back by hand, check.py sees they do not match the file
    import shutil as su
    other = make(os.path.join(d, "old"), cfg={"formats": ["gif"], "fps": 10, "gif_fps": 10})
    render(other)
    su.copytree(os.path.join(d, "old", "work", "frames"), os.path.join(d, "work", "frames-gif"))
    code, out = check(os.path.join(d, "motion.gif"), good)
    expect(out, "rendered frames", "WARN")
    assert code == 1, out


@case
def end_hold_ignores_the_encoders_keyframe(d):
    # a 9 s, 30 fps reveal that settles at 6.5 s: x264 puts a keyframe at frame 250 (8.3 s)
    comp = make(d, cfg={"loop": False, "fps": 30, "duration": 9, "width": 640, "height": 360},
                pos="const u = Math.min(1, t / 6.5); return [60 + 400 * u * u * (3 - 2 * u), 180];")
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("g.fill();\n", "g.fill(); for (let k = 0; k < 2000; k++) { g.fillStyle = `rgba(246,241,231,${(k % 7) / 40})`; g.fillRect((k * 97) % 640, (k * 53) % 360, 3, 3); }\n"))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    held = [ln for ln in line(out, "end hold")]
    assert held and held[0].startswith("PASS") and any(s in held[0] for s in ("2.4", "2.5", "2.6")), out


@case
def twin_with_edge_pixel_noise_passes(d):
    # two renders that differ only in a few anti-aliased edge pixels (as transparent SVG can) still match
    comp = make(d, cfg={"formats": ["webm"], "transparent": True}, bg="transparent")
    render(comp)
    sys.path.insert(0, SCRIPTS)
    import render as rnd
    with open(os.path.join(comp, "motion.json")) as f:
        cfg = json.load(f)
    frames = os.path.join(d, "work", "frames")
    noisy = os.path.join(d, "work", "noisy")
    os.makedirs(noisy)
    for i in range(20):
        src = os.path.join(frames, f"f_{i:05d}.png")
        dst = os.path.join(noisy, f"f_{i:05d}.png")
        if i % 3:
            # scattered single edge pixels, as anti-aliasing differences are
            boxes = ",".join(f"drawbox=x={136 + 7 * k}:y={66 + (k % 2) * 47}:w=1:h=1:color=0x0f766e@0.5:t=fill"
                             for k in range(6))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", boxes, dst], check=True)
        else:
            subprocess.run(["cp", src, dst], check=True)
    twin = os.path.join(d, "twin.webm")
    subprocess.run(rnd.encode_cmd(comp, cfg, noisy, "webm", twin), check=True)
    code, out = check(os.path.join(d, "motion.webm"), comp, "--twin", twin)
    expect(out, "render twice", "PASS")


@case
def seam_one_unprobed_element_pops(d):
    # nine dots on smooth orbits (probed) and one square that drifts and jumps back at the wrap (not probed)
    comp = make(d, cfg={"width": 640, "height": 360, "fps": 15, "duration": 4})
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    html = html.replace("const p = pos(t); g.fillStyle = '#0f766e'; g.beginPath(); g.arc(p[0], p[1], 24, 0, 6.2832); g.fill();",
                        "for (let k = 0; k < 9; k++) { const a = 2 * Math.PI * t / T + k; g.fillStyle = '#0f766e'; g.beginPath(); "
                        "g.arc(70 + k * 60 + 30 * Math.cos(a), 180 + 120 * Math.sin(a), 14, 0, 6.2832); g.fill(); } "
                        "g.fillStyle = '#f59e0b'; g.fillRect(40 + 300 * t / T, 20, 26, 26);")
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("window.probe = t => pos(t);",
                             "window.probe = t => [Math.cos(2 * Math.PI * t / T), Math.sin(2 * Math.PI * t / T)];"))
    render(comp)
    code, out = check(os.path.join(d, "motion.mp4"), comp)
    expect(out, "loop seam (positions)", "PASS")
    expect(out, "loop seam (tiles)", "FAIL")


@case
def twin_catches_small_unseeded_sparkles(d):
    comp = make(d, cfg={"loop": False})
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("g.fill();\n", "g.fill(); g.fillStyle = '#f59e0b'; for (let k = 0; k < 6; k++) "
                             "g.fillRect(Math.random() * 300, Math.random() * 160, 4, 4);\n"))
    render(comp, ok=False)
    render(comp, os.path.join(d, "work", "twin"), ok=False)
    code, out = check(os.path.join(d, "motion.mp4"), comp, "--twin", os.path.join(d, "work", "twin", "motion.mp4"))
    expect(out, "render twice", "FAIL")


@case
def css_animation_fails_the_dry_run(d):
    comp = make(d)
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("canvas{display:block}", "canvas{display:block;animation: pulse 1.3s infinite}"
                             "@keyframes pulse{50%{opacity:.8}}"))
    code, out = sh(os.path.join(SCRIPTS, "render.py"), comp, "--dry-run")
    assert code == 1 and "CSS animation or transition" in out, out


@case
def seam_blink_that_recurs_through_the_loop_passes(d):
    # stars that blink on and off (periods T, T/2, T/4) and change state at the wrap: not a pop
    comp = make(d, cfg={"width": 640, "height": 360, "formats": ["gif"], "gif_fps": 10, "duration": 4})
    with open(os.path.join(comp, "index.html")) as f:
        html = f.read()
    with open(os.path.join(comp, "index.html"), "w") as f:
        f.write(html.replace("g.fill();\n", "g.fill(); g.fillStyle = '#f6f1e7'; for (let k = 0; k < 24; k++) { "
                             "const per = T / [1, 2, 4][k % 3]; if ((t % per) < per / 2) g.fillRect(20 + k * 25, "
                             "30 + (k % 5) * 60, 8, 8); }\n"))
    render(comp)
    code, out = check(os.path.join(d, "motion.gif"), comp)
    expect(out, "loop seam (tiles)", "PASS")


@case
def clock_rule_reads_css_not_comments(d):
    sys.path.insert(0, SCRIPTS)
    import render as rnd
    fine = ["<style>.a{transition: none;}</style>", "<style>.a{animation: none !important}</style>",
            "<style>/* Ring animation: draws on over 1.3 s */</style>", "<script>const b = {at: 1.6, transition: 0.4};</script>"]
    bad = ["<style>.a{transition-property: opacity; transition-duration: .6s}</style>",
           "<style>.a{animation: pulse 1s infinite}</style>", "<div style=\"transition: opacity 1s\"></div>",
           "<script>el.style.transition = 'opacity 1s';</script>", "<svg><animate attributeName='x'/></svg>",
           "<style>@keyframes p{}</style>"]

    def flagged(html):
        css = rnd.css_of("index.html", html)
        return any(rnd.CSS_CLOCK.search(ln) for ln in css.splitlines()) or any(rnd.JS_CLOCK.search(ln) for ln in html.splitlines())
    assert not any(flagged(h) for h in fine), [h for h in fine if flagged(h)]
    assert all(flagged(h) for h in bad), [h for h in bad if not flagged(h)]


def main():
    pick = sys.argv[1] if len(sys.argv) > 1 else ""
    failed = 0
    for fn in CASES:
        if pick not in fn.__name__:
            continue
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(d)
                print(f"ok    {fn.__name__}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL  {fn.__name__}\n{str(e)[:3000]}")
    print("RESULT: FAIL" if failed else "RESULT: PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
