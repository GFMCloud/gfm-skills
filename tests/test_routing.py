"""Repository-only regression tests for routing, HTML modes and stage isolation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
EXPLICIT = set("""
    animation-render asset-review automation brag de-ai grill html-visuals jev long-project model-choice
    page-design retro scrollback second-opinion teach wizard
""".split())
AUTO = set("""
    agent-setup data-matching deploy-verify doc-digest doc-vs-reality fault-trace
    handoff intake planning project-start proof-of-work research
""".split())


class Routing(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual({p.parent.name for p in SKILLS.glob("*/SKILL.md")}, AUTO | EXPLICIT)
        self.assertEqual({p.parent.name for p in (ROOT / "evals").glob("*/cases.yaml")}, AUTO | EXPLICIT)
        for name in AUTO | EXPLICIT:
            with self.subTest(name=name):
                cases = yaml.safe_load((ROOT / "evals" / name / "cases.yaml").read_text())["cases"]
                self.assertGreaterEqual(len(cases), 3)
                for case in cases:
                    self.assertIsInstance(case["prompt"], str)
                    self.assertTrue(all(isinstance(item, str) for item in case["expect"]))
                settings = SKILLS / name / "agents/openai.yaml"
                if name in AUTO:
                    self.assertFalse(settings.exists())
                else:
                    self.assertIs(yaml.safe_load(settings.read_text())["policy"]["allow_implicit_invocation"], False)
                    triggers = yaml.safe_load((ROOT / "evals" / name / "triggers.yaml").read_text())
                    self.assertGreaterEqual(len(triggers["should"]), 3)
                    for prompt in triggers["should_not"]:
                        self.assertFalse(prompt.startswith("$" + name + " "))
                    for prompt in triggers["should"]:
                        prefix, _, body = prompt.partition(" ")
                        self.assertEqual(prefix, "$" + name)
                        self.assertIn(body, triggers["should_not"])


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env["HOME"] = str(self.cwd)

    def call(self, *args, code=0):
        result = subprocess.run([sys.executable, *args], cwd=self.cwd, env=self.env,
                                text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_visual_modes(self):
        src = SKILLS / "html-visuals"
        scripts = self.cwd / "html-visuals/scripts"
        shutil.copytree(src / "scripts", scripts, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(src / "references", scripts.parent / "references")
        apply = scripts / "apply_brand.py"
        for mode, wrong, fixture, accent, font in [
            ("deck", "diagram", "branded", "--hilite", "--font"),
            ("diagram", "deck", "branded-project", "--gold", "--diagram-font"),
        ]:
            with self.subTest(mode=mode):
                old = self.cwd / (mode + "s") / "local"
                shutil.copytree(ROOT / "evals/html-visuals/files" / fixture / ".agents/brand", old)
                tokens = old / "tokens.json"
                tokens.write_text(json.dumps(dict(json.loads(tokens.read_text()), font="Mono", text="#123456")))
                local = scripts.parent / "local"
                shutil.copytree(old, local)
                for kind in ("template", "example"):
                    page = self.cwd / f"{mode}-{kind}.html"
                    shutil.copyfile(src / "assets" / page.name, page)
                    if kind == "example":
                        self.call(scripts / f"validate_{mode}.py", page)
                    self.assertIn("Brand: local", self.call(apply, page))
                    html = page.read_text()
                    self.assertIn(f"{accent}: #db2777", html)
                    self.assertIn(f"{font}: Mono", html)
                    self.assertIn("--ink: #123456", html)
                    if mode == "diagram":
                        self.assertIn(":root:not(.dark) { --ink: #123456;", html)
                    self.assertIn("engine marker missing", self.call(scripts / f"validate_{wrong}.py", page, code=1))
                    if kind == "example":
                        self.call(scripts / f"validate_{mode}.py", page)
                project = self.cwd / ".agents/brand"
                shutil.copytree(src / "local.example", project)
                self.assertIn("Brand: project", self.call(apply, page))
                self.assertEqual(tokens.read_bytes(), (local / "tokens.json").read_bytes())
                shutil.rmtree(project)
                shutil.rmtree(local)
                self.assertIn("Brand: default", self.call(apply, page))
        page.write_text('<style id="brand"></style>function setFlow(key) function go(n)')
        self.assertIn("exactly one", self.call(apply, page, code=1))

    def test_preflight_stages(self):
        script = SKILLS / "long-project/scripts/preflight.py"
        manifest = self.cwd / "preflight.json"

        def run(*args, code=0):
            manifest.write_text(json.dumps({"systems": systems}))
            return self.call(script, manifest, *args, code=code)

        def system(name):
            return dict(name=name, stages=[name], covers=name, fix="check access",
                        control=dict(run="test -f absent", why="absent file"),
                        read=dict(run="printf ok", expect="contains:ok"),
                        write=dict(run=f"printf ok | tee {name}", expect="contains:ok"))

        build, release = system("build"), system("release")
        systems = [build, release]
        release["shared"] = True
        run("--check")
        run("--stage", "orient")
        run(code=2)
        self.assertEqual(list(self.cwd.iterdir()), [manifest])
        run("--stage", "build")
        self.assertTrue((self.cwd / "build").exists())
        run("--stage", "release", code=1)
        self.assertFalse((self.cwd / "release").exists())
        run("--stage", "release", "--allow-shared", "release")
        self.assertTrue((self.cwd / "release").exists())
        systems = [build]
        run("--stage", "release", code=2)
        build["stages"] = ["typo"]
        run("--stage", "build", code=2)
        del build["stages"]
        build["read"]["run"] = "false"
        self.assertIn("write: NOT RUN", run(code=1))


if __name__ == "__main__":
    unittest.main()
