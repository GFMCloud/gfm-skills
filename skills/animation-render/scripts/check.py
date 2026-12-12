#!/usr/bin/env python3
"""Check a rendered motion file the way a viewer gets it: decoded, frame by frame.

Usage:
  python3 check.py <file> --composition <comp> [--twin <second render>] [--live] [--flat-start-ok]
  python3 check.py <file> --fps 30 --duration 4 [--loop] [--transparent] [--beats 0,1.2,3.5] [--colour '#0f766e']

<file> is the finished file (mp4, webm, mov, gif) or a folder of f_00000.png frames. With
--composition the duration, fps, loop, beats, colours, transparency and audio come from its
motion.json, and a loop's seam is also tested on window.probe(t). Without it, --fps is the file's
frame rate (a GIF's too). Writes stills, a contact sheet and check-report.txt to
<file's folder>/work/check-<format>/ (or --out-dir); a transparent file's stills are laid over grey.
Ends with RESULT: PASS or FAIL.
Needs ffmpeg and ffprobe; --live and the probe test need Playwright. Downloads nothing.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render  # noqa: E402  (same folder: load(), open_page(), need_playwright())

VP9_ALPHA = "libvpx-vp9" in subprocess.run(["ffmpeg", "-hide_banner", "-decoders"], capture_output=True,
                                           errors="replace").stdout if shutil.which("ffmpeg") else False
SMALL_W = 256          # width for motion analysis (grey)
COLOUR_W = 480         # width for colour sampling (nearest neighbour, no blending)
MOVED = 8              # a pixel "moved" when its grey value changes by more than this
STILL_SHARE = 0.0005   # a frame pair is still when fewer than this share of pixels moved
HUMAN = [
    "Watch it at full speed, twice: does the easing feel deliberate, and is every word readable in time?",
    "Look at the contact sheet: anything clipped, overlapping or off-brand at a transition?",
    "Play it where it will live (the site, the video editor, the feed) and on a phone.",
]


class Report:
    def __init__(self):
        self.lines, self.failed = [], False

    def add(self, level, name, detail):
        self.lines.append(f"{level:<5} {name}: {detail}")
        if level == "FAIL":
            self.failed = True
        print(self.lines[-1], flush=True)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, errors="replace")


def ffin(src, fps):
    """ffmpeg input arguments for a file or a frames folder. VP9 alpha is decoded only by libvpx."""
    if os.path.isdir(src):
        return ["-framerate", str(fps), "-i", os.path.join(src, "f_%05d.png")]
    if src.lower().endswith(".webm") and VP9_ALPHA:
        return ["-c:v", "libvpx-vp9", "-i", src]
    return ["-i", src]


def probe(src):
    if os.path.isdir(src):
        return {"streams": [], "format": {}}
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", src])
    try:
        return json.loads(r.stdout or "{}")
    except ValueError:
        return {"streams": [], "format": {}}


def small_size(w, h, target):
    tw = min(target, w)
    return tw, max(2, int(round(h * tw / w / 2.0)) * 2)


def decode(src, fps, w, h, pix="gray", select=None, flags="neighbor"):
    """Raw decoded frames as a list of bytes, scaled to w x h (nearest neighbour unless flags says)."""
    vf = f"scale={w}:{h}:flags={flags},format={pix}"
    if select is not None:
        vf = "select='" + "+".join(f"eq(n\\,{i})" for i in select) + "'," + vf
    cmd = ["ffmpeg", "-v", "error"] + ffin(src, fps) + ["-map", "0:v:0", "-vf", vf, "-fps_mode", "passthrough",
                                                        "-f", "rawvideo", "-"]
    data = subprocess.run(cmd, capture_output=True).stdout
    size = w * h * {"gray": 1, "rgb24": 3, "rgba": 4}[pix]
    return [data[i:i + size] for i in range(0, len(data) - size + 1, size)]


def grey_frames(src, fps, w, h, alpha):
    """Grey frames for motion analysis. A transparent file is laid over mid grey first, so its
    content (dark or light) and its alpha both count."""
    return grey_frames_at(src, fps, w, h, alpha, None)


def mad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a) or 1)


def moved(a, b, limit=MOVED):
    return sum(1 for x, y in zip(a, b) if abs(x - y) > limit) / float(len(a) or 1)


def stats(fr):
    n = float(len(fr) or 1)
    mean = sum(fr) / n
    return mean, (sum((x - mean) ** 2 for x in fr) / n) ** 0.5


def median(xs):
    s = sorted(xs)
    return s[len(s) // 2] if s else 0.0


def framemd5(src, fps, pix):
    cmd = ["ffmpeg", "-v", "error"] + ffin(src, fps) + ["-map", "0:v:0", "-pix_fmt", pix, "-f", "framemd5", "-"]
    r = run(cmd)
    return [ln.split(",")[-1].strip() for ln in r.stdout.splitlines() if ln and not ln.startswith("#")]


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def gif_loop(path):
    with open(path, "rb") as f:
        data = f.read()
    i = data.find(b"NETSCAPE2.0")
    if i < 0 or len(data) < i + 16:
        return None  # plays once
    return data[i + 13] | (data[i + 14] << 8)  # 0 = forever


def check_facts(rep, src, info, exp):
    fps, dur = exp["fps"], exp["duration"]
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if os.path.isdir(src):
        n = len(glob.glob(os.path.join(src, "f_*.png")))
        rep.add("INFO", "file", f"frames folder, {n} frames at {fps} fps = {n / fps:.3f} s")
        got = n / float(fps)
    elif v is None:
        rep.add("FAIL", "file", "no video stream (ffprobe)")
        return None, None
    else:
        frames = int(v.get("nb_read_frames") or 0)
        fmtname = info.get("format", {}).get("format_name", "?")
        got = float(info.get("format", {}).get("duration") or 0)
        rep.add("INFO", "file", f"{fmtname}, {v.get('codec_name')} {v.get('width')}x{v.get('height')}, "
                                f"{v.get('pix_fmt')}, {frames} frames, {got:.3f} s, {os.path.getsize(src) / 1e6:.2f} MB")
        size = (v.get("width"), v.get("height"))
        if exp.get("size") and src.lower().endswith(".gif"):
            exp["size"] = (exp.get("gif_width") or exp["size"][0], None)
            size = (size[0], None)
        if exp.get("size") and size != exp["size"]:
            rep.add("FAIL", "size", f"{size[0]}x{size[1]}, expected {exp['size'][0]}x{exp['size'][1]}")
        if v.get("codec_name") in ("h264", "hevc", "vp9", "prores", "av1"):
            tags = (v.get("color_space"), v.get("color_primaries"), v.get("color_transfer"))
            if None in tags or "unknown" in tags:
                rep.add("WARN", "colour tags", f"untagged {tags}: players guess the matrix and colours can shift; "
                                                "render.py tags BT.709")
            else:
                rep.add("PASS", "colour tags", "/".join(tags))
        if src.lower().endswith(".gif"):
            loop = gif_loop(src)
            want = exp.get("gif_loop", True)
            if want and loop != 0:
                rep.add("FAIL", "gif loop", "the GIF does not loop forever" + ("" if loop is None else f" (loops {loop})"))
            else:
                rep.add("PASS", "gif loop", "loops forever" if loop == 0 else "plays once, as asked")
            r = run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=duration_time",
                     "-of", "csv=p=0", src])
            ds = [float(x) for x in r.stdout.split() if re.match(r"^[\d.]+$", x)]
            if ds:
                got = sum(ds)
                uneven = sorted(set(round(d, 2) for d in ds))
                rep.add("WARN" if len(uneven) > 1 else "PASS", "gif timing",
                        f"{len(ds)} frames, delays {uneven} s, total {got:.2f} s" +
                        (" (uneven: use a frame rate that divides 100)" if len(uneven) > 1 else ""))
    if abs(got - dur) > 1.0 / fps + 1e-3:
        rep.add("FAIL", "duration", f"{got:.3f} s, expected {dur:g} s (more than one frame off)")
    else:
        rep.add("PASS", "duration", f"{got:.3f} s (expected {dur:g} s)")
    return v, got


def check_alpha(rep, src, fps, size, sample_idx):
    """transparent: true must give a file with see-through pixels."""
    w, h = small_size(size[0], size[1], COLOUR_W)
    frames = decode(src, fps, w, h, "rgba", select=sample_idx)
    share = max((sum(1 for a in fr[3::4] if a < 250) / float(len(fr) // 4 or 1) for fr in frames), default=0.0)
    if share == 0:
        rep.add("FAIL", "transparency", "transparent is set but every sampled pixel is solid; give html and body a "
                                        "transparent background and use webm or mov")
    else:
        rep.add("PASS", "transparency", f"up to {share * 100:.0f}% of a frame is see-through")


def check_twin(rep, src, twin, fps, alpha, size):
    pix = "rgba" if alpha else "rgb24"
    a, b = framemd5(src, fps, pix), framemd5(twin, fps, pix)
    if not a or not b:
        rep.add("FAIL", "render twice", "could not decode one of the two renders")
        return
    if len(a) != len(b):
        rep.add("FAIL", "render twice", f"frame counts differ: {len(a)} and {len(b)}")
        return
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if not diff:
        rep.add("PASS", "render twice", f"all {len(a)} decoded frames identical")
        return
    # Chromium's anti-aliasing (on transparent SVG above all) can differ between two renders in thin,
    # scattered edge pixels. Drawing from the clock or chance changes a solid area (a dot, a sparkle,
    # a caret), however small: count pixels that differ by more than 16 grey levels and whose 2 x 2
    # block all differ, at up to 640 px wide
    w, h = small_size(size[0], size[1], 640)
    worst, at, broad = 0, diff[0], 0.0
    for k in range(0, len(diff), 30):
        chunk = diff[k:k + 30]
        fa = grey_frames_at(src, fps, w, h, alpha, chunk, flags="area")
        fb = grey_frames_at(twin, fps, w, h, alpha, chunk, flags="area")
        for i, x, y in zip(chunk, fa, fb):
            m = int.from_bytes(bytes(1 if abs(p - q) > 16 else 0 for p, q in zip(x, y)), "little")
            blob = bin(m & (m >> 8) & (m >> (8 * w)) & (m >> (8 * (w + 1)))).count("1")
            if blob > worst:
                worst, at = blob, i
            # a faint difference spread over much of the frame (a fade on the clock) is not thin either
            broad = max(broad, sum(1 for p, q in zip(x, y) if abs(p - q) > 4) / float(len(x) or 1))
    if broad > 0.02:
        rep.add("FAIL", "render twice", f"{len(diff)} of {len(a)} decoded frames differ faintly over "
                                        f"{broad * 100:.0f}% of a frame: a fade or move runs on the clock, not t")
    elif worst >= 2:
        rep.add("FAIL", "render twice", f"{len(diff)} of {len(a)} decoded frames differ, most at frame {at} "
                                        f"({at / fps:.3f} s, a solid area of {worst} pixels at {w} px wide): "
                                        "something draws from the clock or chance, not t, or the twin is from "
                                        "before an edit (rerun both renders)")
    else:
        rep.add("PASS", "render twice", f"{len(diff)} of {len(a)} frames differ only in thin edge pixels "
                                        "(anti-aliasing); no solid area differs")


def content_share(src, fps, size, alpha):
    """Share of frame 0's pixels, at full size, that differ from its most common grey by more than 4."""
    w, h = size
    fr = grey_frames_at(src, fps, w, h, alpha, [0])
    if not fr:
        return 0.0
    fr = fr[0]
    counts = [fr.count(bytes([v])) for v in range(256)]
    mode = counts.index(max(counts))
    far = bytes(1 if abs(v - mode) > 4 else 0 for v in range(256))
    return fr.translate(far).count(1) / float(len(fr) or 1)


def grey_frames_at(src, fps, w, h, alpha, select, flags="neighbor"):
    if not alpha:
        return decode(src, fps, w, h, "gray", select=select, flags=flags)
    out = []
    for fr in decode(src, fps, w, h, "rgba", select=select, flags=flags):
        r, g, b, a = fr[0::4], fr[1::4], fr[2::4], fr[3::4]
        out.append(bytes(((77 * rr + 150 * gg + 29 * bb) * aa // 255 + 128 * (255 - aa) * 256 // 255) >> 8
                         for rr, gg, bb, aa in zip(r, g, b, a)))
    return out


def rendered_frames(rep, src, comp, is_gif, fps, sw, sh, alpha, decoded):
    """The lossless frames render.py encoded this file from, if they sit next to it and match it.
    Encoders add keyframes and palette changes that look like motion; these frames do not."""
    if not comp or os.path.isdir(src):
        return None
    work = os.path.join(os.path.dirname(src.rstrip(os.sep)), "work")
    try:
        with open(os.path.join(work, "render.json"), encoding="utf-8") as f:
            made = json.load(f).get("outputs", {}).get(os.path.basename(src))
    except (OSError, ValueError):
        made = None
    st = os.stat(src)
    if made != [st.st_size, int(st.st_mtime)]:
        rep.add("INFO", "rendered frames", "no record that the frames next to this file made it; judged on the "
                                           "decoded file")
        return None
    folder = os.path.join(work, "frames-gif") if is_gif and os.path.isdir(os.path.join(work, "frames-gif")) \
        else os.path.join(work, "frames")
    if len(glob.glob(os.path.join(folder, "f_*.png"))) != len(decoded):
        return None
    lossless = grey_frames(folder, fps, sw, sh, alpha)
    if len(lossless) != len(decoded):
        return None
    diffs = [mad(a, b) for a, b in zip(lossless, decoded)]
    # lossy encodes sit about 2 grey levels from their source on average (measured on grainy loops);
    # older or other frames differ far more, everywhere or in a few frames
    if median(diffs) > 5 or max(diffs) > 3 * median(diffs) + 3:
        i = diffs.index(max(diffs))
        rep.add("WARN", "rendered frames", f"the frames in {os.path.relpath(folder, os.path.dirname(work))} do not "
                                           f"match this file (frame {i} differs by {diffs[i]:.1f}); stale? Judged on "
                                           "the decoded file only")
        return None
    rep.add("INFO", "rendered frames", f"seam and end hold judged on the {len(lossless)} lossless frames this file "
                                       f"was encoded from (they match it within {max(diffs):.1f})")
    return lossless, folder


def check_ends(rep, frames, fps, flat_ok, loop, alpha, share0, hold_frames=None):
    hold_frames = hold_frames or frames  # lossless frames have no codec noise, so a smaller share counts
    m0, s0 = stats(frames[0])
    m1, s1 = stats(frames[-1])
    if share0 < 0.0002:
        if alpha:
            rep.add("INFO", "first frame", "fully transparent: usual for an overlay that builds in over footage")
        else:
            lvl = "INFO" if flat_ok else "FAIL"
            rep.add(lvl, "first frame", f"flat (mean luma {m0:.0f}, spread {s0:.1f}); it is the thumbnail and the "
                                        "frame people see before play" + ("; accepted as asked" if flat_ok else
                                        "; draw something there, or pass --flat-start-ok if a blank start is "
                                        "deliberate"))
    else:
        rep.add("PASS", "first frame", f"has content ({share0 * 100:.2f}% of pixels differ from the background)")
    if not loop:
        # compare with the last frame, not the previous one, so a slow fade still counts as change
        hold = 0
        for i in range(len(hold_frames) - 2, -1, -1):
            if moved(hold_frames[i], hold_frames[-1], 4) > (0.0001 if hold_frames is not frames else STILL_SHARE):
                break
            hold += 1
        secs = (hold + 1) / float(fps)
        lvl = "WARN" if secs < 0.8 else "PASS"
        rep.add(lvl, "end hold", f"the last {secs:.2f} s are still" +
                (" (under 0.8 s: a reveal's end may not read; fine if it is meant to keep moving)" if lvl == "WARN" else ""))
        if s1 < 3 and not alpha:
            rep.add("WARN", "last frame", f"flat (mean luma {m1:.0f}); the video ends on nothing")
    return [mad(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]


def check_seam(rep, frames, fps, probe_ok=False, name="loop seam (pixels)", vname="loop seam (velocity)", soft=None):
    """Seam tests on grey frames. With soft set, a FAIL is reported as WARN with that note."""
    def add(level, nm, detail):
        if soft and level == "FAIL":
            level, detail = "WARN", detail + "; " + soft
        rep.add(level, nm, detail)
    n = len(frames)
    if n < 8:
        rep.add("WARN", "loop seam", "fewer than 8 frames; not judged")
        return
    d1 = [mad(frames[i], frames[(i + 1) % n]) for i in range(n)]          # step i -> i+1, d1[n-1] is the seam
    d2 = [mad(frames[(i - 1) % n], frames[(i + 1) % n]) for i in range(n)]  # span across frame i
    near = [k % n for k in list(range(-5, -1)) + list(range(1, 5))]
    base1 = median([d1[k] for k in near])
    base2 = median([d2[k] for k in near[:3] + near[-3:]])
    seam = d1[n - 1]
    if base1 < 0.05:
        if seam > 1.0:
            add("FAIL", name, f"hard cut at the seam: step {seam:.2f} where the frames around it barely move "
                              f"({base1:.3f})")
        else:
            add("WARN", name, f"too little motion near the seam to judge by pixels (step {seam:.3f}); the probe "
                              "test decides")
        return
    # a duplicate frame is a still step between two ordinary ones; at a turning point (a sway or a
    # rest at the seam) the steps next to the seam are just as small, so it is not flagged
    if seam < 0.02 * base1 + 0.01 and seam < 0.25 * min(d1[n - 2], d1[0]):
        if probe_ok and min(d1[n - 2], d1[0]) < 0.5 * base1:
            # mirror-equal frames either side of a turning point look like a duplicate: motion slows
            # into the seam, and the probe, which sees the page's own numbers, shows it is continuous
            add("WARN", name, f"the last frame equals the first (step {seam:.3f}), but the probe shows positions "
                              "and speed continuous: frames mirrored around a turning point")
        else:
            add("FAIL", name, f"the last frame equals the first (step {seam:.3f}): the loop holds a duplicate "
                              "frame; render t = i/fps for i = 0..n-1 only")
    elif seam > 1.6 * base1 + 0.3:
        add("FAIL", name, f"jump at the seam: step {seam:.2f} against {base1:.2f} nearby")
    else:
        add("PASS", name, f"step at the seam {seam:.2f}, nearby {base1:.2f}")
    low = min(d2[0], d2[n - 1]) / (base2 or 1)
    high = max(d2[0], d2[n - 1]) / (base2 or 1)
    if high > 1.8:
        add("FAIL", vname, f"speed jumps at the seam: span {max(d2[0], d2[n - 1]):.2f} against {base2:.2f} nearby")
    elif low < 0.5:
        # pixels cannot tell a turning point (a sway at its edge) from a bounce; the probe can
        add("WARN", vname, f"motion turns at the seam (span {min(d2[0], d2[n - 1]):.2f} against {base2:.2f}): a "
                           "natural turning point or a bounce; the probe decides")
    else:
        add("PASS", vname, f"span across the seam {d2[0]:.2f}/{d2[n - 1]:.2f}, nearby {base2:.2f}")


def check_seam_tiles(rep, frames, w, h, name="loop seam (tiles)"):
    """One element that pops at the wrap is lost in a whole-frame average. Split the analysis frames
    (256 px wide) into 8 px tiles, about 60 px of a 1080p frame, and fail a tile whose step at the wrap
    stands out against the steps around it and the largest step it takes anywhere: a blink that
    recurs through the loop is not a pop. A pop smaller than about 20 px at 1080p can go unseen
    here; the probe is what covers it."""
    n = len(frames)
    if n < 8:
        return
    cols, rows = max(1, w // 8), max(1, h // 8)
    tw, th = w // cols, h // rows

    def tiles(a, b):
        out = [0] * (cols * rows)
        for y in range(rows * th):
            r = (y // th) * cols
            row_a, row_b = a[y * w:y * w + cols * tw], b[y * w:y * w + cols * tw]
            for c in range(cols):
                out[r + c] += sum(abs(p - q) for p, q in zip(row_a[c * tw:(c + 1) * tw], row_b[c * tw:(c + 1) * tw]))
        return [v / float(tw * th) for v in out]
    seam = tiles(frames[n - 1], frames[0])
    steps = {i: tiles(frames[i], frames[i + 1]) for i in range(n - 1)}
    around = [steps[i] for i in (n - 3, n - 2, 0, 1) if i in steps]
    worst, where = 0.0, None
    for k in range(cols * rows):
        near = max(s[k] for s in around)
        most = max(s[k] for s in steps.values())
        # a pop stands out against the steps right around the wrap (a fast shape passing through
        # does not) and against every step the tile takes anywhere (a recurring blink does not)
        excess = min(seam[k] - (2.5 * near + 3), seam[k] - (1.5 * most + 3))
        if excess > worst:
            worst, where = excess, (k, seam[k], most)
    if where:
        k, s, b = where
        rep.add("FAIL", name, f"one area jumps at the wrap: the tile at {100 * (k % cols + 0.5) / cols:.0f}% across, "
                              f"{100 * (k // cols + 0.5) / rows:.0f}% down changes by {s:.1f}, more than it ever "
                              f"changes in one step elsewhere ({b:.1f}); something there does not return to its "
                              "start (cover it in probe(t))")
    else:
        rep.add("PASS", name, f"no area of the frame jumps at the wrap ({cols * rows} tiles)")


def flat(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return [float(v)]
    if isinstance(v, (list, tuple)):
        return [x for item in v for x in flat(item)]
    if isinstance(v, dict):
        return [x for k in sorted(v) for x in flat(v[k])]
    return []


def check_probe(rep, comp, cfg):
    """Positions and velocities of what moves, from window.probe(t), at both ends of the period."""
    sync_playwright = render.need_playwright()
    T = render.frame_count(cfg) / float(cfg["fps"])
    h = 1.0 / (cfg["fps"] * 20)
    with sync_playwright() as p:
        browser, page = render.open_page(p, comp, cfg)
        try:
            if not page.evaluate("typeof window.probe === 'function'"):
                rep.add("FAIL", "loop seam (probe)", "the page has no window.probe(t); a loop must define it, returning "
                                                     "the numbers that move (positions, angles, cos and sin of phases)")
                return False
            ts = [0.0, h, T - h, T] + [T * k / 48.0 for k in range(48)]
            vals = [flat(page.evaluate("async t => await window.probe(t)", t)) for t in ts]
        finally:
            render.close(browser)
    if not vals[0] or any(len(v) != len(vals[0]) for v in vals):
        rep.add("FAIL", "loop seam (probe)", "window.probe(t) must return the same count of numbers at every t")
        return False
    p0, ph, pTh, pT = vals[:4]
    if all(max(v[k] for v in vals[4:]) == min(v[k] for v in vals[4:]) for k in range(len(p0))):
        rep.add("WARN", "loop seam (probe)", "every probe value is constant over the loop; return the numbers that "
                                             "actually move, or the probe proves nothing")
        return False
    bad_pos, bad_vel, wrapped = [], [], []
    for k in range(len(p0)):
        series = [v[k] for v in vals[4:]]
        span = (max(series) - min(series)) or 1.0
        if abs(pT[k] - pTh[k]) > 0.5 * span:
            wrapped.append(f"#{k}")
            continue
        if abs(pT[k] - p0[k]) > 0.005 * span + 1e-9:
            bad_pos.append(f"#{k}: {p0[k]:.4g} at 0 s, {pT[k]:.4g} at {T:g} s")
        v0, vT = (ph[k] - p0[k]) / h, (pT[k] - pTh[k]) / h
        steps = [series[(i + 1) % 48] - series[i] for i in range(48)]
        vmax = max([abs(s) / (T / 48.0) for s in steps if abs(s) <= 0.5 * span] or [1.0]) or 1.0
        if abs(v0 - vT) > 0.05 * vmax + 1e-9:
            bad_vel.append(f"#{k}: {vT:.4g}/s arriving, {v0:.4g}/s leaving")
    if wrapped:
        rep.add("FAIL", "loop seam (probe)", f"value(s) {', '.join(wrapped[:6])} wrap around at the seam (a phase "
                                             "running 0 to 1?); return cos and sin of 2*PI*phase instead, so the test "
                                             "sees a continuous value")
    if bad_pos:
        rep.add("FAIL", "loop seam (positions)", "values do not return to the start: " + "; ".join(bad_pos[:4]))
    elif not wrapped:
        rep.add("PASS", "loop seam (positions)", f"{len(p0)} value(s) return to their start")
    if bad_vel:
        rep.add("FAIL", "loop seam (velocity, probe)", "speed changes at the seam: " + "; ".join(bad_vel[:4]))
    elif not wrapped:
        rep.add("PASS", "loop seam (velocity, probe)", f"{len(p0)} value(s) leave the seam at the speed they arrive")
    return not (wrapped or bad_pos or bad_vel)


def check_live(rep, comp, cfg):
    """For a page that plays itself: it moves without seek, and holds a visible still under reduced motion."""
    sync_playwright = render.need_playwright()
    url = render.page_url(comp)
    with open(os.path.join(comp, "index.html"), encoding="utf-8", errors="replace") as f:
        html = f.read()
    refs = [r for m in re.finditer(r"""(?:src|href)\s*=\s*["']([^"'#]+)|url\(\s*["']?([^"')#]+)""", html)
            for r in [m.group(1) or m.group(2)] if r and not r.strip().startswith("data:")]
    if refs:
        rep.add("FAIL", "live page is one file", f"index.html refers to {', '.join(sorted(set(refs))[:4])}; inline "
                                                 "it (or use a data: URL) so motion.html works on its own")
    else:
        rep.add("PASS", "live page is one file", "index.html refers to no other file")
    shots = {}
    with sync_playwright() as p:
        for mode in ("no-preference", "reduce"):
            browser = render.launch(p)
            try:
                page = browser.new_page(viewport={"width": cfg["width"], "height": cfg["height"]}, reduced_motion=mode)
                page.goto(url, wait_until="load")
                page.wait_for_timeout(400)
                a = page.screenshot(type="png")
                page.wait_for_timeout(500)
                b = page.screenshot(type="png")
                blank = page.evaluate("""() => { const c = document.querySelector('canvas');
                  if (!c) return null; const g = c.getContext('2d'); if (!g) return null;
                  const d = g.getImageData(0, 0, c.width, c.height).data; let s = new Set();
                  for (let i = 0; i < d.length && s.size < 3; i += 4 * 997) s.add(d[i] + ',' + d[i+1] + ',' + d[i+2] + ',' + d[i+3]);
                  return s.size < 2; }""")
                shots[mode] = (a, b, blank)
            finally:
                render.close(browser)
    moving = shots["no-preference"][0] != shots["no-preference"][1]
    still = shots["reduce"][0] == shots["reduce"][1]
    rep.add("PASS" if moving else "FAIL", "live playback", "the page animates on its own" if moving else
            "two screenshots 0.5 s apart are identical: the page does not play by itself")
    if not still:
        rep.add("FAIL", "reduced motion", "still moves under prefers-reduced-motion: reduce; draw the poster frame "
                                          "once instead")
    elif shots["reduce"][2]:
        rep.add("FAIL", "reduced motion", "holds still but its canvas is blank; draw the poster frame instead")
    else:
        rep.add("PASS", "reduced motion", "holds a still frame when the viewer asks for reduced motion")


def solid_count(fr, w, step, rgb, tol, alpha):
    """Pixels of this colour (within tol) whose 2x2 block is all this colour: solid areas, not the
    anti-aliased edge between two other colours."""
    m = -1
    for c, plane in zip(rgb, (fr[0::step], fr[1::step], fr[2::step])):
        m &= int.from_bytes(plane.translate(bytes(1 if abs(v - c) <= tol else 0 for v in range(256))), "little")
    if alpha:
        m &= int.from_bytes(fr[3::step].translate(bytes(1 if v >= 250 else 0 for v in range(256))), "little")
    e = m & (m >> 8) & (m >> (8 * w)) & (m >> (8 * (w + 1)))
    return bin(e).count("1")


def check_colours(rep, src, fps, size, sample_idx, colours, tol, alpha):
    pix, step = ("rgba", 4) if alpha else ("rgb24", 3)
    full = decode(src, fps, size[0], size[1], pix, select=sample_idx)
    w, h = small_size(size[0], size[1], COLOUR_W)
    pix, step = ("rgba", 4) if alpha else ("rgb24", 3)
    frames = decode(src, fps, w, h, pix, select=sample_idx)
    if not frames:
        rep.add("FAIL", "brand colours", "could not decode sample frames")
        return
    for hx in colours:
        r0, g0, b0 = hexrgb(hx)
        best, best_at, share = 999, None, 0.0
        for idx, fr in zip(sample_idx, frames):
            hits, n = 0, len(fr) // step
            for j in range(0, len(fr), step):
                if alpha and fr[j + 3] < 250:
                    continue
                d = max(abs(fr[j] - r0), abs(fr[j + 1] - g0), abs(fr[j + 2] - b0))
                if d < best:
                    best, best_at = d, (idx, (fr[j], fr[j + 1], fr[j + 2]))
                if d <= tol:
                    hits += 1
            share = max(share, hits / float(n or 1))
        if best_at is None:
            rep.add("FAIL", "brand colour", f"{hx}: no solid pixels to measure")
            continue
        got = "#%02x%02x%02x" % best_at[1]
        s1 = max([solid_count(fr, size[0], step, (r0, g0, b0), tol, alpha) for fr in full] or [0])
        s2 = max([solid_count(fr, size[0], step, (r0, g0, b0), 2 * tol, alpha) for fr in full] or [0]) if s1 < 4 else s1
        detail = (f"{hx}: closest decoded {got} (off by {best}) at {best_at[0] / float(fps):.2f} s; "
                  f"{s1} solid pixels within {tol} at full size")
        if s1 >= 4:
            rep.add("PASS", "brand colour", detail)
        elif s2 >= 4:
            why = "GIF palette dithering" if src.lower().endswith(".gif") else "4:2:0 video"
            rep.add("WARN", "brand colour", detail + f", {s2} within {2 * tol}: thin shapes lose colour in {why}; "
                                                     "check a larger area of it before changing anything")
        else:
            rep.add("FAIL", "brand colour", detail + ": no solid area of this colour. Either it is drawn "
                                                     "off-shade, or only translucently or as hairlines (then it "
                                                     "cannot be measured: leave it out of 'colours' and say so)")


def first_sound(path, stream="0:a:0"):
    """Seconds of silence at the start of an audio stream, or None if it is silent throughout."""
    r = run(["ffmpeg", "-v", "info", "-i", path, "-map", stream, "-af", "silencedetect=n=-60dB:d=0.02",
             "-f", "null", "-"])
    m0 = re.search(r"silence_start: (-?[\d.]+)", r.stderr)
    if not m0 or float(m0.group(1)) > 0.01:
        return 0.0
    m1 = re.search(r"silence_end: ([\d.]+)", r.stderr)
    if not m1:
        return None
    return float(m1.group(1))


def media_seconds(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def check_audio(rep, src, info, cfg, comp, got_dur):
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    want = cfg.get("audio") if cfg else None
    if not a:
        if want and not src.lower().endswith(".gif"):
            rep.add("FAIL", "audio", "motion.json sets audio but the file has no audio stream")
        return
    adur = float(a.get("duration") or info.get("format", {}).get("duration") or 0)
    rep.add("PASS" if abs(adur - got_dur) <= 0.05 else "FAIL", "audio length",
            f"{adur:.3f} s against video {got_dur:.3f} s")
    onset = first_sound(src)
    if onset is None or onset >= got_dur - 0.05:
        rep.add("INFO" if not want else "FAIL", "audio", "the audio track is silent" +
                ("" if want else " (a silent track is fine; editors sometimes expect one)"))
        return
    exp = None
    if want:
        source = os.path.join(comp, want["file"])
        lead = first_sound(source) or 0.0
        exp = float(want.get("at", 0)) + lead
        length = media_seconds(source)
        if length and float(want.get("at", 0)) + length > got_dur + 0.01:
            rep.add("WARN", "audio tail", f"the sound runs {float(want.get('at', 0)) + length - got_dur:.2f} s past the "
                                          "end and is cut off; trim or fade it")
    detail = f"first sound at {onset:.3f} s" + (f" (planned {exp:.3f} s)" if exp is not None else "")
    rep.add("FAIL" if exp is not None and abs(onset - exp) > 0.1 else "PASS", "audio onset", detail)
    r = run(["ffmpeg", "-v", "info", "-i", src, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"])
    li = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    pk = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    if li:
        peak = float(pk[-1]) if pk and pk[-1] != "-inf" else -99.0
        lvl = "WARN" if peak > -1.0 else "INFO"
        rep.add(lvl, "loudness", f"integrated {li[-1]} LUFS, true peak {peak:.1f} dBFS" +
                (" (above -1 dBFS: may clip after re-encoding)" if lvl == "WARN" else ""))


def contact_sheet(src, fps, size, times, out_dir, n_frames, alpha=False):
    """Stills around each beat and each detected transition, tiled 3 across."""
    idx = sorted(set(min(n_frames - 1, max(0, int(round((t + dt) * fps)))) for t in times for dt in (-0.2, 0.0, 0.2)))
    w, h = small_size(size[0], size[1], COLOUR_W)
    sdir = os.path.join(out_dir, "stills")
    if os.path.isdir(sdir):
        shutil.rmtree(sdir)
    os.makedirs(sdir)
    uniq = sorted(set(idx))
    vf = "select='" + "+".join(f"eq(n\\,{i})" for i in uniq) + f"',scale={w}:{h}:flags=lanczos"
    run(["ffmpeg", "-v", "error"] + ffin(src, fps) + ["-map", "0:v:0", "-vf", vf, "-fps_mode", "passthrough",
                                                     os.path.join(sdir, "u_%04d.png")])
    made = sorted(glob.glob(os.path.join(sdir, "u_*.png")))
    names = {}
    for i, path in zip(uniq, made):
        dest = os.path.join(sdir, f"still_{i / float(fps):07.3f}s.png")
        os.rename(path, dest)
        if alpha:
            render.on_grey(dest)  # a white title on a transparent frame is invisible otherwise
        names[i] = dest
    seq = os.path.join(sdir, "seq")
    os.makedirs(seq)
    legend = []
    for k, i in enumerate(i for i in idx if i in names):
        shutil.copyfile(names[i], os.path.join(seq, f"s_{k:04d}.png"))
        legend.append(f"{i / float(fps):.2f}s")
    rows = (len(legend) + 2) // 3
    sheet = os.path.join(out_dir, "contact-sheet.png")
    run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(seq, "s_%04d.png"), "-vf",
         f"tile=3x{max(1, rows)}:padding=6:color=gray", "-frames:v", "1", sheet])
    shutil.rmtree(seq)
    return sheet if os.path.isfile(sheet) else None, legend


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--composition")
    ap.add_argument("--twin", help="a second render of the same composition, to compare frame by frame")
    ap.add_argument("--fps", type=int, help="the file's frame rate (without --composition)")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--transparent", action="store_true")
    ap.add_argument("--beats", help="comma-separated beat times in seconds")
    ap.add_argument("--colour", action="append", default=[], help="#rrggbb to find in the decoded frames")
    ap.add_argument("--tol", type=int, default=6, help="colour tolerance per 8-bit channel (default 6)")
    ap.add_argument("--live", action="store_true", help="the deliverable is the page itself: test it plays and "
                                                        "respects reduced motion")
    ap.add_argument("--flat-start-ok", action="store_true", help="a blank first frame is deliberate")
    ap.add_argument("--out-dir")
    a = ap.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            print(f"check: {tool} is missing; ask the user to install it")
            return 3
    src = os.path.abspath(a.file)
    if not os.path.exists(src):
        print(f"check: no such file: {a.file}")
        return 2
    cfg, comp = {}, None
    if a.composition:
        comp = os.path.abspath(a.composition)
        cfg, fails, _ = render.load(comp)
        if fails:
            for f in fails:
                print(f"FAIL  {f}")
            print("check: motion.json does not validate; fix it first (render.py --dry-run)")
            return 2
    is_gif = src.lower().endswith(".gif")
    fps = a.fps or ((cfg.get("gif_fps", 25) if is_gif else cfg.get("fps")) if cfg else None)
    dur = a.duration or (render.frame_count(cfg) / float(cfg["fps"]) if cfg else None)
    if not fps or not dur:
        print("check: give --composition, or --fps and --duration")
        return 2
    loop = a.loop or bool(cfg.get("loop"))
    beats = [float(x) for x in a.beats.split(",")] if a.beats else [float(b["at"]) for b in cfg.get("beats", [])]
    colours = a.colour or cfg.get("colours", [])
    alpha = a.transparent or bool(cfg.get("transparent"))
    kind = "frames" if os.path.isdir(src) else os.path.splitext(src)[1].lstrip(".").lower()
    out_dir = os.path.abspath(a.out_dir) if a.out_dir else os.path.join(os.path.dirname(src.rstrip(os.sep)), "work",
                                                                        f"check-{kind}")
    os.makedirs(out_dir, exist_ok=True)

    rep = Report()
    info = probe(src)
    exp = {"fps": fps, "duration": dur, "gif_loop": cfg.get("gif_loop", True), "gif_width": cfg.get("gif_width"),
           "size": (cfg["width"], cfg["height"]) if cfg else None}
    v, got = check_facts(rep, src, info, exp)
    if got is None:
        print("RESULT: FAIL")
        return 1
    if os.path.isdir(src):
        first = sorted(glob.glob(os.path.join(src, "f_*.png")))[0]
        r = run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", first])
        size = tuple(int(x) for x in r.stdout.strip().split(",")[:2])
    else:
        size = (int(v["width"]), int(v["height"]))
    if a.twin:
        check_twin(rep, src, os.path.abspath(a.twin), fps, alpha, size)
    else:
        rep.add("WARN", "render twice", "not run: render a second copy (render.py --out-dir <output>/work/twin) "
                                        "and pass it with --twin")
    sw, sh = small_size(size[0], size[1], SMALL_W)
    frames = grey_frames(src, fps, sw, sh, alpha)
    if not frames:
        rep.add("FAIL", "decode", "no frames decoded")
        print("RESULT: FAIL")
        return 1
    n = len(frames)
    sample = sorted(set([min(n - 1, int(round(b * fps))) for b in beats] + [n - 1] +
                        [int(n * k / 8) for k in range(8)]))
    if alpha:
        check_alpha(rep, src, fps, size, sample)
    lossless, lossless_dir = rendered_frames(rep, src, comp, is_gif, fps, sw, sh, alpha, frames) or (None, None)
    steps = check_ends(rep, frames, fps, a.flat_start_ok, loop, alpha, content_share(src, fps, size, alpha), lossless)
    if loop:
        probe_ok = check_probe(rep, comp, cfg) if comp else False
        if not comp:
            rep.add("WARN", "loop seam (probe)", "no composition: positions and velocity judged by pixels only")
        if lossless:
            # judge the animation on the lossless frames; the decoded file's seam also carries the
            # encoder (a keyframe or a palette change at the wrap), which is reported but not failed
            fails_before = sum(1 for ln in rep.lines if ln.startswith("FAIL"))
            check_seam(rep, lossless, fps, probe_ok)
            check_seam_tiles(rep, lossless, sw, sh)
            if sum(1 for ln in rep.lines if ln.startswith("FAIL")) == fails_before:
                soft = ("the rendered frames pass, so this comes from encoding (a keyframe or a palette change at "
                        "the wrap), not from the animation")
                check_seam(rep, frames, fps, probe_ok, "loop seam (pixels, decoded)", "loop seam (velocity, decoded)",
                           soft=soft)
        else:
            check_seam(rep, frames, fps, probe_ok)
            check_seam_tiles(rep, frames, sw, sh)
    if a.live:
        if comp:
            check_live(rep, comp, cfg)
        else:
            rep.add("WARN", "live playback", "--live needs --composition")
    # transitions: the biggest frame-to-frame changes away from the planned beats
    med = median(steps) or 0.01
    extra = []
    for i in sorted(range(len(steps)), key=lambda i: -steps[i])[:12]:
        t = (i + 1) / float(fps)
        if steps[i] > 4 * med and all(abs(t - b) > 0.3 for b in beats + extra):
            extra.append(t)
        if len(extra) >= 3:
            break
    marks = sorted(set(beats + extra + ([0.0, dur] if loop else [])))  # a loop's wrap gets stills too
    sheet, legend = contact_sheet(src, fps, size, marks, out_dir, n, alpha)
    rep.add("INFO", "stills", f"{len(legend)} stills around {len(beats)} beat(s) and {len(extra)} other "
                              f"transition(s): {sheet or 'contact sheet not made'}")
    if sheet:
        rep.add("INFO", "contact sheet order", ", ".join(legend))
    if colours:
        check_colours(rep, src, fps, size, sample, colours, a.tol, alpha)
    else:
        rep.add("WARN", "brand colour", "no colours given; nothing measured")
    if not os.path.isdir(src):
        check_audio(rep, src, info, cfg, comp, got)
    rep.lines.append("")
    rep.lines.append("Needs a human eye:")
    rep.lines += [f"- {h}" for h in HUMAN]
    result = "RESULT: FAIL" if rep.failed else "RESULT: PASS"
    rep.lines.append(result)
    with open(os.path.join(out_dir, "check-report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(rep.lines) + "\n")
    print("\nNeeds a human eye:\n" + "\n".join(f"- {h}" for h in HUMAN))
    print(f"Report: {os.path.join(out_dir, 'check-report.txt')}")
    print(result)
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
