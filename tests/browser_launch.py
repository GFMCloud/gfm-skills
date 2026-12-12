#!/usr/bin/env python3
"""Prove every skill script that starts Chromium does it in the way that doesn't crash it.

Usage: python3 tests/browser_launch.py

Each skill installs alone, so each script carries its own launch() and close(). With a stand-in for
playwright (no browser needed), this checks for every script under skills/ that calls chromium.launch:
in a known sandbox the one-process flags come first, elsewhere the normal launch does, the other one
is the fallback, and pages are closed before the browser. Exits 1 if any case misbehaves.
"""
import ast
import importlib.util
import os
import pathlib
import sys

SKILLS = pathlib.Path(__file__).resolve().parent.parent / "skills"
SANDBOX_VARS = ("SANDBOX_RUNTIME", "CODEX_SANDBOX")


class Fake:
    """Playwright, browser, context and page in one; records what is called on it."""

    def __init__(self, failures=0, page_error=False):
        self.failures, self.page_error, self.launches, self.closed = failures, page_error, [], []
        self.chromium, self.contexts, self.pages = self, [self], [Page(self)]

    def launch(self, args=(), **_):
        self.launches.append("--single-process" in args and "--no-zygote" in args)
        if len(self.launches) <= self.failures:
            raise RuntimeError("did not start")
        return self

    def close(self):
        self.closed.append("browser")


class Page:
    def __init__(self, owner):
        self.owner = owner

    def close(self):
        self.owner.closed.append("page")
        if self.owner.page_error:
            raise RuntimeError("Target page, context or browser has been closed")


def load(path, sandbox):
    for v in SANDBOX_VARS:
        os.environ.pop(v, None)
    if sandbox:
        os.environ[sandbox] = "1"
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location("script_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def browser_closes(tree):
    """Lines that close a browser directly, outside close()."""
    inside = {id(n) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "close" for n in ast.walk(f)}
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "close" and isinstance(n.func.value, ast.Name) and n.func.value.id in ("b", "browser")
            and id(n) not in inside]


def problems(path):
    out = []
    for sandbox in (None, *SANDBOX_VARS):
        m = load(path, sandbox)
        pw = Fake(failures=1)
        m.launch(pw)
        want = [True, False] if sandbox else [False, True]
        if pw.launches != want:
            out.append(f"{sandbox or 'no sandbox'}: one-process flags per try were {pw.launches}, expected {want}")
    b = Fake()
    m.close(b)
    if b.closed != ["page", "browser"]:
        out.append(f"close() closed {b.closed}, expected the page, then the browser")
    m.close(Fake(page_error=True))  # must not raise: the work is done by then
    direct = browser_closes(ast.parse(path.read_text(encoding="utf-8")))
    if direct:
        out.append(f"closes the browser without close() on line(s) {direct}")
    return out


def main():
    scripts = [p for p in sorted(SKILLS.glob("*/scripts/*.py")) if "chromium.launch(" in p.read_text(encoding="utf-8")]
    bad = 0
    for p in scripts:
        try:
            found = problems(p)
        except Exception as e:
            found = [f"{type(e).__name__}: {e}"]
        bad += bool(found)
        print(f"{'BAD ' if found else 'ok  '} {p.relative_to(SKILLS)}")
        for f in found:
            print("     " + f)
    print(f"{len(scripts) - bad} of {len(scripts)} scripts start and close Chromium safely")
    sys.exit(1 if bad or not scripts else 0)


if __name__ == "__main__":
    main()
