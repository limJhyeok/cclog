#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: SessionStart - Ensures .claude/logs is in .gitignore and writes session banner."""

import json
import os
import subprocess
import sys
from datetime import datetime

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


def get_git_branch(cwd: str) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return ""


def write_session_banner(git_root: str, session_id: str, cwd: str):
    log_dir = os.path.join(git_root, ".claude", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"{session_id}.log")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    branch = get_git_branch(cwd)
    project_name = os.path.basename(git_root)

    line = f"\n━━━ SESSION START {now} [{branch}] {project_name} ━━━\n"

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line)


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    session_id = data.get("session_id", "")
    git_root = get_git_root(cwd)
    ensure_gitignore(git_root)
    if session_id:
        write_session_banner(git_root, session_id, cwd)


if __name__ == "__main__":
    main()
