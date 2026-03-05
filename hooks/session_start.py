#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: SessionStart - Ensures .claude/logs is in .gitignore."""

import json
import os
import subprocess
import sys

GITIGNORE_ENTRY = ".claude/logs"
_GITIGNORE_VARIANTS = {GITIGNORE_ENTRY, GITIGNORE_ENTRY + "/"}


def get_git_root(cwd: str) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return cwd


def ensure_gitignore(git_root: str):
    gitignore_path = os.path.join(git_root, ".gitignore")

    if os.path.exists(gitignore_path):
        with open(gitignore_path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        if any(line.strip() in _GITIGNORE_VARIANTS for line in lines):
            return
        with open(gitignore_path, "a", encoding="utf-8") as f:
            f.write(f"\n{GITIGNORE_ENTRY}\n")
    else:
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write(f"{GITIGNORE_ENTRY}\n")


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    git_root = get_git_root(cwd)
    ensure_gitignore(git_root)


if __name__ == "__main__":
    main()
