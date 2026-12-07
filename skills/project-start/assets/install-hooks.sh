#!/bin/sh
# Turns on this repo's git hooks (.githooks/). Run once per clone: sh tools/install-hooks.sh
# A machine with a machine-wide secret scan (a global core.hooksPath folder holding
# .agent-git-hooks) runs its scan on every commit, then the folder that agents.repoHooks names; a
# local core.hooksPath would switch that scan off, so there the repo opts in with agents.repoHooks.
# Anywhere else, core.hooksPath points git at .githooks directly.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
chmod +x "$root"/.githooks/*
g=$(git config --global --get core.hooksPath || true)
case $g in "~/"*) g=$HOME/${g#"~/"} ;; esac
if [ -n "$g" ] && [ -f "$g/.agent-git-hooks" ]; then
  git -C "$root" config --local --unset-all core.hooksPath 2>/dev/null || true
  git -C "$root" config --local agents.repoHooks .githooks
  echo "hooks enabled: machine-wide secret scan ($g), then .githooks (agents.repoHooks)"
else
  git -C "$root" config --local core.hooksPath .githooks
  echo "hooks enabled: core.hooksPath = $(git -C "$root" config core.hooksPath)"
fi
