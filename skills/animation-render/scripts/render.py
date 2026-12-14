#!/usr/bin/env python3
"""Render a motion composition (index.html + motion.json) to finished files.

Usage:
  python3 render.py <composition> --dry-run               check the composition, render nothing
  python3 render.py <composition> --stills 0,1.5,beats    stills to <output>/work/stills/
  python3 render.py <composition> [--out-dir <folder>]    render every format in motion.json

<output> is the composition folder's parent unless --out-dir is given. The page defines
window.seek(t) (may be async) and draws each frame from t alone. Files are written as
<output>/motion.<ext> plus <output>/motion.poster.png. Capturing needs Playwright with Chromium;
encoding needs ffmpeg. --dry-run needs neither. Nothing is downloaded or installed here.
"""
import argparse
import glob
import pathlib
import json
import os
import re
import shutil
import subprocess
import sys

FORMATS = ("mp4", "webm", "mov", "gif", "png")
REMOTE = re.compile(r"""(?:src|href|poster|srcset|data)\s*=\s*["'](?:https?:)?//|url\(\s*["']?(?:https?:)?//|"""
                    r"""@import\s+(?:url\()?\s*["'](?:https?:)?//|(?:fetch|import)\s*\(\s*["'`](?:https?:)?//|"""
                    r"""new\s+(?:WebSocket|EventSource)\s*\(""", re.I)
ABSOLUTE = re.compile(r"""file://|["'(]\s*/(?:Users|home|private|tmp|var|opt|Volumes|mnt|srv|root)/|["'(]\s*[A-Za-z]:[\\/]""")
CLOCK = re.compile(r"Date\.now|performance\.now|new Date\(|Math\.random|<video[^>]*autoplay", re.I)
CSS_CLOCK = re.compile(r"(?<![\w-])(?:animation|transition)(?:-[a-z-]+)?\s*:(?!\s*(?:none|0s?)\b)|@keyframes", re.I)
JS_CLOCK = re.compile(r"\.style\.(?:animation|transition)\w*\s*=(?!\s*['\"](?:none|)['\"])|\.animate\s*\(\s*\[|<animate", re.I)
STYLE_BLOCK = re.compile(r"<style[^>]*>(.*?)</style>|style\s*=\s*\"([^\"]*)\"", re.I | re.S)


def css_of(rel, text):
    """The CSS in a file (a .css file, or <style> blocks and style attributes), comments removed,
    keeping line numbers."""
    if rel.lower().endswith(".css"):
        css = text
    else:
        css = list(" " * len(text))
        for m in STYLE_BLOCK.finditer(text):
            g = 1 if m.group(1) is not None else 2
            css[m.start(g):m.end(g)] = text[m.start(g):m.end(g)]
        css = "".join(css)
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), css, flags=re.S)
SEEK = re.compile(r"window\.seek\s*=|function\s+seek\s*\(", re.I)
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def inside(comp, rel):
    if not isinstance(rel, str) or not rel or os.path.isabs(rel) or rel.startswith(("~", "file:")):
        return None
    full = os.path.realpath(os.path.join(comp, rel))
    return full if full.startswith(os.path.realpath(comp) + os.sep) else None


def frame_count(cfg):
    return int(round(float(cfg["duration"]) * cfg["fps"]))


def load(comp):
    """Read and validate motion.json and index.html. Returns (cfg, fails, warns)."""
    fails, warns, cfg = [], [], {}
    page, manifest = os.path.join(comp, "index.html"), os.path.join(comp, "motion.json")
    if not os.path.isfile(page):
        fails.append("no index.html in the composition folder")
    if not os.path.isfile(manifest):
        fails.append("no motion.json in the composition folder")
    else:
        try:
            with open(manifest, encoding="utf-8") as f:
                cfg = json.load(f)
        except ValueError as e:
            fails.append(f"motion.json is not valid JSON: {e}")
        if not isinstance(cfg, dict):
            fails.append("motion.json must be a JSON object")
            cfg = {}
    for key in ("width", "height"):
        v = cfg.get(key)
        if not (isinstance(v, int) and not isinstance(v, bool) and 16 <= v <= 4096 and v % 2 == 0):
            fails.append(f"'{key}' must be an even whole number of pixels, 16 to 4096 (got {v!r})")
    fps = cfg.get("fps")
    if not (isinstance(fps, int) and not isinstance(fps, bool) and 1 <= fps <= 60):
        fails.append(f"'fps' must be a whole number 1 to 60 (got {fps!r})")
        fps = None
    dur = cfg.get("duration")
    if not num(dur) or not 0 < dur <= 120:
        fails.append(f"'duration' must be seconds, more than 0 and at most 120 (got {dur!r})")
        dur = None
    loop = cfg.get("loop", False)
    if not isinstance(loop, bool):
        fails.append("'loop' must be true or false")
    if dur and fps and abs(dur * fps - round(dur * fps)) > 1e-6:
        msg = f"duration {dur}s x {fps} fps is not a whole number of frames"
        (fails if loop else warns).append(msg + ("; a loop's period must land on a frame" if loop else ""))
    fmts = cfg.get("formats", ["mp4"])
    if not isinstance(fmts, list) or not fmts or any(f not in FORMATS for f in fmts):
        fails.append(f"'formats' must be a list drawn from {', '.join(FORMATS)} (got {fmts!r})")
        fmts = []
    alpha = cfg.get("transparent", False)
    if not isinstance(alpha, bool):
        fails.append("'transparent' must be true or false")
    elif alpha and "mp4" in fmts:
        fails.append("mp4 (H.264) has no alpha channel; use webm or mov for a transparent file")
    if "gif" in fmts:
        gfps = cfg.get("gif_fps", 25)
        if not (isinstance(gfps, int) and not isinstance(gfps, bool) and 1 <= gfps <= 50):
            fails.append(f"'gif_fps' must be a whole number 1 to 50 (got {gfps!r})")
        else:
            if 100 % gfps:
                warns.append(f"gif_fps {gfps} does not divide 100: GIF delays are in hundredths of a second, "
                             "so frame times round and the length drifts (use 10, 20, 25 or 50)")
            if dur and loop and abs(dur * gfps - round(dur * gfps)) > 1e-6:
                fails.append(f"duration {dur}s x gif_fps {gfps} is not a whole number of frames; the GIF loop would jump")
        gw = cfg.get("gif_width")
        if gw is not None and not (isinstance(gw, int) and not isinstance(gw, bool) and 16 <= gw <= 4096):
            fails.append(f"'gif_width' must be a whole number of pixels (got {gw!r})")
    beats = cfg.get("beats")
    if not isinstance(beats, list) or not beats:
        fails.append("'beats' must list the timestamped beats: [{\"at\": seconds, \"show\": what must be visible}, ...]")
    else:
        last = -1
        for i, b in enumerate(beats, 1):
            if not isinstance(b, dict) or not num(b.get("at")) or not isinstance(b.get("show"), str) or not b["show"].strip():
                fails.append(f"beat {i} needs 'at' (seconds) and 'show' (what must be visible then)")
                continue
            if dur and not 0 <= b["at"] <= dur:
                fails.append(f"beat {i} at {b['at']}s is outside the video (0 to {dur}s)")
            if b["at"] < last:
                fails.append(f"beat {i} at {b['at']}s comes before the beat above it")
            last = b["at"]
    cols = cfg.get("colours", [])
    if not isinstance(cols, list) or any(not isinstance(c, str) or not HEX.match(c) for c in cols):
        fails.append("'colours' must be a list of #rrggbb values (the brand colours the check measures)")
    poster = cfg.get("poster", 0)
    if not num(poster) or (dur and not 0 <= poster < dur):
        fails.append(f"'poster' must be a time inside the video (got {poster!r})")
    audio = cfg.get("audio")
    if audio is not None:
        if not isinstance(audio, dict):
            fails.append("'audio' must be an object or null")
        else:
            full = inside(comp, audio.get("file"))
            if not full:
                fails.append(f"audio file must be a relative path inside the composition (got {audio.get('file')!r})")
            elif not os.path.isfile(full):
                fails.append(f"audio file not found: {audio['file']}")
            if not num(audio.get("at", 0)) or audio.get("at", 0) < 0 or (dur and audio.get("at", 0) >= dur):
                fails.append("audio 'at' must be a time inside the video")
            v = audio.get("volume", 1.0)
            if not num(v) or not 0 <= v <= 1:
                fails.append(f"audio volume must be 0 to 1 (got {v!r})")
            if fmts == ["gif"] or fmts == ["png"] or set(fmts) <= {"gif", "png"}:
                warns.append("audio is set but no chosen format carries sound (gif, png)")
    if os.path.isfile(page):
        code = ""
        for path in sorted(glob.glob(os.path.join(comp, "**", "*"), recursive=True)):
            if not path.lower().endswith((".html", ".htm", ".js", ".mjs", ".css", ".svg")) or not os.path.isfile(path):
                continue
            rel = os.path.relpath(path, comp)
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
            code += text
            css_lines = css_of(rel, text).splitlines()
            for i, line in enumerate(text.splitlines(), 1):
                if REMOTE.search(line):
                    fails.append(f"{rel}:{i}: loads something remote; copy it into the composition (with the user's agreement)")
                if ABSOLUTE.search(re.sub(r'\s(?:inkscape|sodipodi):[\w-]+="[^"]*"', "", line)):
                    fails.append(f"{rel}:{i}: absolute or file:// path; use a path relative to the composition")
                if (i <= len(css_lines) and CSS_CLOCK.search(css_lines[i - 1])) or JS_CLOCK.search(line):
                    fails.append(f"{rel}:{i}: CSS animation or transition runs on the browser's clock, not on t; "
                                 "compute that motion in seek(t) instead")
                m = CLOCK.search(line)
                if m:
                    warns.append(f"{rel}:{i}: '{m.group(0)}' can tie frames to the clock; seek(t) must draw from t "
                                 "alone (the render-twice check shows it when it changes a visible area; check by reading the code too)")
        for m in re.finditer(r"""(?:src|href)\s*=\s*["']([^"'#?]+)|url\(\s*["']?([^"')#?]+)""", code):
            ref = (m.group(1) or m.group(2) or "").strip()
            if not ref or re.match(r"^(?:[a-z]+:|//)", ref, re.I):
                continue
            if not inside(comp, ref):
                fails.append(f"'{ref}' is outside the composition; copy it in and use a path inside it")
        if not SEEK.search(code):
            fails.append("no 'window.seek =' or 'function seek(' in the composition; the render needs window.seek(t)")
    return cfg, fails, warns


def page_url(comp):
    return pathlib.Path(os.path.realpath(comp), "index.html").as_uri()  # quotes '#', spaces and the like


# Some agent sandboxes (on macOS among others) stop Chromium's helper processes from starting.
# Running it as one process avoids that. Inside a known sandbox use that first: there a normal
# launch crashes Chromium, and macOS shows a crash report each time.
SAFE_ARGS = ["--single-process", "--no-zygote"]
SANDBOXED = bool(os.environ.get("SANDBOX_RUNTIME") or os.environ.get("CODEX_SANDBOX"))


def launch(p):
    first_args, then_args = (SAFE_ARGS, []) if SANDBOXED else ([], SAFE_ARGS)
    try:
        return p.chromium.launch(headless=True, args=first_args)
    except Exception as first:
        try:
            return p.chromium.launch(headless=True, args=then_args)
        except Exception:
            raise first


def close(browser):
    """Close the pages, then the browser: as one process, Chromium often crashes if a page is still open."""
    try:
        for context in browser.contexts:
            for page in context.pages:
                page.wait_for_selector("html", state="attached", timeout=3000)  # page.close() hangs on a stuck page
                page.close()
        browser.close()
    except Exception:
        pass  # stuck or already gone; playwright stops the browser when it exits


def open_page(p, comp, cfg):
    """A fresh browser and page at the composition, fonts and images loaded."""
    browser = launch(p)
    try:
        page = browser.new_page(viewport={"width": cfg["width"], "height": cfg["height"]}, device_scale_factor=1)
        # a page that also plays itself must not start its own clock while it is being rendered
        page.add_init_script("window.MOTION_RENDER = true;")
        page.goto(page_url(comp), wait_until="load")
        page.wait_for_function("typeof window.seek === 'function'", timeout=10000)
        # load every declared font face now, so canvas text never draws in a fallback font first
        page.evaluate("""async () => { await Promise.all([...document.fonts].map(f => f.load().catch(() => null)));
          await document.fonts.ready;
          await Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))); }""")
    except Exception:
        close(browser)
        raise
    return browser, page


def page_warnings(page, cfg):
    """Layout problems that pass every pixel check: a default body margin, a canvas smaller than the frame."""
    out = []
    m = page.evaluate("getComputedStyle(document.body).margin")
    if m not in ("0px", "0px 0px", "0px 0px 0px 0px"):
        out.append(f"body margin is {m}: the frame gets a border and the content shifts; set html, body {{ margin: 0 }}")
    sw, sh = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
    if sw > cfg["width"] or sh > cfg["height"]:
        out.append(f"the page is {sw}x{sh}, larger than the {cfg['width']}x{cfg['height']} frame; content is cut off")
    return out


def need_playwright():
    try:
        from playwright.sync_api import sync_playwright
        return sync_playwright
    except ImportError:
        args = " ".join("'" + a.replace("'", "'\\''") + "'" for a in [os.path.abspath(sys.argv[0])] + sys.argv[1:])
        print(f"render: Playwright is not installed for this Python ({sys.executable}). Another python3 on this "
              "machine may have it (try /usr/bin/python3). Otherwise, with the user's agreement, run:\n"
              f"  uv run --with playwright python {args}\n"
              "Never turn off a sandbox to start the browser.")
        sys.exit(3)


def capture(comp, cfg, times, path_for):
    sync_playwright = need_playwright()
    alpha = bool(cfg.get("transparent"))
    with sync_playwright() as p:
        try:
            browser, page = open_page(p, comp, cfg)
        except Exception as e:
            print(f"render: the page did not start: {str(e).splitlines()[0][:300]}\n"
                  "If it timed out waiting for seek: window.seek must be set by a classic script or assigned to "
                  "window inside a module. If Chromium is missing, ask the user before running: "
                  "playwright install chromium")
            sys.exit(3)
        for w in page_warnings(page, cfg):
            print(f"WARN  {w}")
        for n, t in enumerate(times):
            try:
                page.evaluate("""async t => { await window.seek(t);
                  if (document.fonts.status !== 'loaded') { await document.fonts.ready; await window.seek(t); } }""", t)
            except Exception as e:
                close(browser)
                print(f"render: window.seek({t:.4f}) failed: {str(e).splitlines()[0][:300]}")
                sys.exit(1)
            page.screenshot(path=path_for(n, t), type="png", omit_background=alpha)
            if n and n % 60 == 0:
                print(f"  {n}/{len(times)} frames", flush=True)
        close(browser)


COLOUR_TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def encode_cmd(comp, cfg, frames, fmt, out):
    """ffmpeg command for one format. Frames are full-range sRGB PNGs; video formats are converted
    with the BT.709 matrix and tagged, so players do not guess the matrix and shift the colours."""
    fps, dur, alpha = cfg["fps"], frame_count(cfg) / cfg["fps"], bool(cfg.get("transparent"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(frames, "f_%05d.png")]
    audio = cfg.get("audio")
    if fmt == "gif":
        # frames were captured at gif_fps itself (see main), so no frame is dropped or doubled
        gfps = cfg.get("gif_fps", 25)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(gfps), "-i", os.path.join(frames, "f_%05d.png")]
        scale = f"scale={cfg['gif_width']}:-2:flags=lanczos," if cfg.get("gif_width") else ""
        pal = "palettegen=stats_mode=full" + (":reserve_transparent=1" if alpha else "")
        use = "paletteuse=dither=sierra2_4a" + (":alpha_threshold=128" if alpha else "")
        loop = ["-loop", "0"] if cfg.get("gif_loop", True) else ["-loop", "-1"]
        return cmd + ["-vf", f"{scale}split[a][b];[a]{pal}[p];[b][p]{use}"] + loop + [out]
    vf = "scale=out_color_matrix=bt709:out_range=tv"
    tag = ",setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
    if fmt == "mp4":
        venc = ["-vf", vf + ",format=yuv420p" + tag, "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-movflags", "+faststart"] + COLOUR_TAGS
        aenc = ["-c:a", "aac", "-b:a", "192k"]
    elif fmt == "webm":
        venc = ["-vf", vf + (",format=yuva420p" if alpha else ",format=yuv420p") + tag, "-c:v", "libvpx-vp9",
                "-crf", "28", "-b:v", "0", "-row-mt", "1"] + COLOUR_TAGS
        aenc = ["-c:a", "libopus", "-b:a", "160k"]
    else:  # mov: ProRes 4444 with alpha, else ProRes 422 HQ
        venc = ["-vf", vf + (",format=yuva444p10le" if alpha else ",format=yuv422p10le") + tag, "-c:v", "prores_ks",
                "-profile:v", "4" if alpha else "3"] + COLOUR_TAGS
        aenc = ["-c:a", "pcm_s16le"]
    if audio:
        cmd += ["-i", inside(comp, audio["file"])]
        ms = int(round(float(audio.get("at", 0)) * 1000))
        chain = f"[1:a]adelay={ms}:all=1,volume={audio.get('volume', 1.0)},apad,atrim=0:{dur:.6f}[a]"
        return cmd + ["-filter_complex", chain, "-map", "0:v", "-map", "[a]"] + venc + aenc + \
            ["-r", str(fps), "-t", f"{dur:.6f}", out]
    return cmd + venc + ["-r", str(fps), "-t", f"{dur:.6f}", out]


def still_times(spec, cfg):
    times = []
    for part in spec.split(","):
        part = part.strip()
        if part == "beats":
            times += [float(b["at"]) for b in cfg["beats"]]
        elif part:
            times.append(float(part))
    end = frame_count(cfg) / cfg["fps"]
    # a beat at the very end is shown as the last frame
    return [min(t, end - 1.0 / cfg["fps"]) for t in times]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("composition")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stills", help="comma-separated times in seconds; 'beats' adds every beat time")
    ap.add_argument("--out-dir", help="folder for the finished files (default: the composition's parent)")
    a = ap.parse_args()
    comp = os.path.abspath(a.composition)
    if not os.path.isdir(comp):
        print(f"render: not a folder: {a.composition}")
        return 2
    output = os.path.abspath(a.out_dir) if a.out_dir else os.path.dirname(comp)
    cfg, fails, warns = load(comp)
    for w in warns:
        print(f"WARN  {w}")
    for f in fails:
        print(f"FAIL  {f}")
    if fails:
        print(f"render: FAIL ({len(fails)} problem(s)); nothing rendered")
        return 1
    n = frame_count(cfg)
    fmts = cfg.get("formats", ["mp4"])
    if a.dry_run:
        print(f"render: OK. {cfg['width']}x{cfg['height']} at {cfg['fps']} fps, {n} frames ({n / cfg['fps']:g} s), "
              f"{'loop' if cfg.get('loop') else 'plays once'}, formats {', '.join(fmts)}, "
              f"{'transparent' if cfg.get('transparent') else 'opaque'}, {'audio' if cfg.get('audio') else 'no audio'}, "
              f"{len(cfg['beats'])} beat(s)")
        try:
            import playwright  # noqa: F401
            pw = "found"
        except ImportError:
            pw = f"MISSING for {sys.executable}"
        print(f"Tools: ffmpeg {'found' if shutil.which('ffmpeg') else 'MISSING'}, "
              f"ffprobe {'found' if shutil.which('ffprobe') else 'MISSING'}, Playwright {pw} "
              "(Chromium itself is tried by --stills)")
        return 0
    if a.stills:
        try:
            times = still_times(a.stills, cfg)
        except ValueError:
            print("render: --stills takes times in seconds and/or 'beats', e.g. 0,1.5,beats")
            return 2
        bad = [t for t in times if not 0 <= t < n / cfg["fps"]]
        if bad:
            print(f"render: still times outside the video: {bad}")
            return 2
        sdir = os.path.join(output, "work", "stills")
        os.makedirs(sdir, exist_ok=True)
        for old in glob.glob(os.path.join(sdir, "still_*.png")):
            os.remove(old)
        capture(comp, cfg, times, lambda i, t: os.path.join(sdir, f"still_{t:07.3f}s.png"))
        if cfg.get("transparent") and shutil.which("ffmpeg"):
            for s in glob.glob(os.path.join(sdir, "still_*.png")):
                on_grey(s)
            print("render: transparent stills are laid over grey so pale and dark content both show")
        print(f"render: {len(times)} still(s) in {sdir}")
        return 0
    if any(f != "png" for f in fmts) and not shutil.which("ffmpeg"):
        print("render: ffmpeg is missing; ask the user to install it, then rerun")
        return 3
    frames = os.path.join(output, "work", "frames")
    os.makedirs(frames, exist_ok=True)
    for old in glob.glob(os.path.join(frames, "f_*.png")):
        os.remove(old)
    print(f"render: capturing {n} frames (t = i/{cfg['fps']}, i = 0..{n - 1})")
    capture(comp, cfg, [i / cfg["fps"] for i in range(n)], lambda i, t: os.path.join(frames, f"f_{i:05d}.png"))
    order_ok = same_out_of_order(comp, cfg, frames, n) if shutil.which("ffmpeg") else True
    gif_frames = frames
    stale = os.path.join(output, "work", "frames-gif")
    if os.path.isdir(stale) and not ("gif" in fmts and cfg.get("gif_fps", 25) != cfg["fps"]):
        shutil.rmtree(stale)  # left from an earlier render; check.py must not mistake it for this one
    if "gif" in fmts and cfg.get("gif_fps", 25) != cfg["fps"]:
        gfps = cfg.get("gif_fps", 25)
        gn = int(round(float(cfg["duration"]) * gfps))
        gif_frames = os.path.join(output, "work", "frames-gif")
        os.makedirs(gif_frames, exist_ok=True)
        for old in glob.glob(os.path.join(gif_frames, "f_*.png")):
            os.remove(old)
        print(f"render: capturing {gn} GIF frames at {gfps} fps")
        capture(comp, cfg, [i / gfps for i in range(gn)], lambda i, t: os.path.join(gif_frames, f"f_{i:05d}.png"))
    poster_i = min(n - 1, int(round(float(cfg.get("poster", 0)) * cfg["fps"])))
    shutil.copyfile(os.path.join(frames, f"f_{poster_i:05d}.png"), os.path.join(output, "motion.poster.png"))
    written = [os.path.join(output, "motion.poster.png")]
    for fmt in fmts:
        if fmt == "png":
            dest = os.path.join(output, "motion-frames")
            if os.path.isdir(dest):
                shutil.rmtree(dest)
            shutil.copytree(frames, dest)
            written.append(dest + os.sep)
            continue
        out = os.path.join(output, f"motion.{fmt}")
        src_frames = gif_frames if fmt == "gif" else frames
        r = subprocess.run(encode_cmd(comp, cfg, src_frames, fmt, out), capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            print(f"render: ffmpeg failed on {fmt}:\n" + r.stderr[-2000:])
            return 1
        written.append(out)
    for w in written:
        print(f"render: wrote {w}")
    # record what this render made, so check.py trusts work/frames only for these exact files
    record = {"outputs": {}}
    for w in written:
        if os.path.isfile(w):
            st = os.stat(w)
            record["outputs"][os.path.basename(w)] = [st.st_size, int(st.st_mtime)]
    with open(os.path.join(output, "work", "render.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    for ext in FORMATS:
        old = os.path.join(output, f"motion.{ext}")
        if ext not in fmts and ext != "png" and os.path.isfile(old):
            print(f"WARN  {old} is from an earlier render (motion.json no longer asks for {ext}); "
                  "do not deliver it")
    if not order_ok:
        print("FAIL  frames drawn out of order differ from the same frames drawn in sequence: the page carries "
              "state from one frame to the next (trails, accumulated drawing). seek(t) must redraw everything from t")
        return 1
    return 0


def same_out_of_order(comp, cfg, frames, n):
    """Redraw the last, middle and first frames in a fresh page, in that order, and compare."""
    picks = sorted({n - 1, n // 2, 0}, reverse=True)
    tmp = os.path.join(os.path.dirname(frames), "order-check")
    os.makedirs(tmp, exist_ok=True)
    capture(comp, cfg, [i / cfg["fps"] for i in picks], lambda k, t: os.path.join(tmp, f"o_{picks[k]:05d}.png"))
    # Chromium's anti-aliasing depends a little on what was painted before, so allow a few edge
    # pixels to differ; carried drawing (a trail, a leaked globalAlpha) changes far more than that.
    for i in picks:
        a = raw_rgba(os.path.join(tmp, f"o_{i:05d}.png"))
        b = raw_rgba(os.path.join(frames, f"f_{i:05d}.png"))
        if len(a) != len(b):
            return False
        far = sum(1 for x, y in zip(a, b) if abs(x - y) > 16) if a != b else 0
        if far > 0.0005 * len(a):
            return False
    return True


def on_grey(png):
    """Lay a transparent PNG over mid grey in place, so pale and dark content both show."""
    tmp = png + ".grey.png"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x808080:s=16x16", "-i", png,
                        "-filter_complex", "[0][1]scale2ref[bg][fg];[bg][fg]overlay=format=auto", "-frames:v", "1",
                        tmp], capture_output=True)
    if r.returncode == 0 and os.path.isfile(tmp):
        os.replace(tmp, png)


def raw_rgba(png):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                       capture_output=True)
    return r.stdout


if __name__ == "__main__":
    sys.exit(main())
