#!/usr/bin/env python3
"""Compare this library's skills with copies uploaded as claude.ai plugins.

Claude Code syncs uploaded plugins into a local folder (one sub-folder per plugin, each holding
skills/<name>/), usually ~/.claude/plugins/synced/<account id>/. Pass that folder. Each skill prints SAME, DRIFT (files differ; re-upload it) or
NOT UPLOADED. Exit 1 when any uploaded copy has drifted, 2 on bad input or when the folder holds
no uploaded skill at all. --zip DIR writes <name>.zip for each drifted skill, ready to upload.
Reads only; never uploads.

    python3 tools/check_uploads.py <synced plugins folder> [--zip DIR]
"""
import filecmp, glob, os, subprocess, sys, zipfile

SKIP_DIRS = {"local", "__pycache__"}

def files_of(skill_dir):
    """Files git tracks in the skill (minus local/), or every file when git can't say."""
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "."], cwd=skill_dir, capture_output=True,
                             text=True, check=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        out = walk(skill_dir)
    return sorted(f for f in out if f.split("/")[0] not in SKIP_DIRS
                  and os.path.isfile(os.path.join(skill_dir, f)))

def walk(root):
    found = []
    for r, dirs, fs in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        found += [os.path.relpath(os.path.join(r, f), root) for f in fs
                  if not f.startswith(".") and not f.endswith(".pyc")]
    return found

def main(argv):
    zip_dir = None
    if "--zip" in argv:
        i = argv.index("--zip")
        if i + 1 >= len(argv):
            print("--zip needs a folder"); return 2
        zip_dir = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__.strip()); return 2
    synced = argv[0]
    if not os.path.isdir(synced):
        print(f"not a folder: {synced}"); return 2
    lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
    drift = uploaded = 0
    for name in sorted(os.listdir(lib)):
        src = os.path.join(lib, name)
        if not os.path.isfile(os.path.join(src, "SKILL.md")):
            continue
        ups = sorted(glob.glob(os.path.join(glob.escape(synced), "*", "skills", name)))
        if not ups:
            print(f"NOT UPLOADED  {name}"); continue
        uploaded += 1
        files = files_of(src)
        for up in ups:
            diff = [f for f in files if not os.path.isfile(os.path.join(up, f))
                    or not filecmp.cmp(os.path.join(src, f), os.path.join(up, f), shallow=False)]
            extra = [f for f in walk(up) if f not in files]
            where = f" ({os.path.basename(os.path.dirname(os.path.dirname(up)))})" if len(ups) > 1 else ""
            if not (diff or extra):
                print(f"SAME          {name}" + where); continue
            drift = 1
            print(f"DRIFT         {name}{where}: {len(diff)} changed or missing, {len(extra)} only in the "
                  f"upload (first: {(diff + extra)[0]})")
            if zip_dir:
                os.makedirs(zip_dir, exist_ok=True)
                with zipfile.ZipFile(os.path.join(zip_dir, name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
                    for f in files:
                        z.write(os.path.join(src, f), os.path.join(name, f))
    if not uploaded:
        print(f"no uploaded skills found under {synced} (expected <plugin>/skills/<name>/)"); return 2
    return drift

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
