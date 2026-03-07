#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: UserPromptSubmit - Records user prompts to session log."""

import json
import os
import subprocess
import sys
from datetime import datetime


MAX_PROMPT = 2000


def get_log_dir(cwd: str) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=5,
        )
        root = result.stdout.strip() if result.returncode == 0 else cwd
    except Exception:
        root = cwd
    log_dir = os.path.join(root, ".claude", "logs")
    os.makedirs(log_dir, exist_ok=True)
    return log_dir


def truncate(s: str, max_len: int) -> str:
    s = s.strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    session_id = data.get("session_id", "")
    prompt = data.get("prompt", "")

    if not prompt or not prompt.strip():
        sys.exit(0)

    log_dir = get_log_dir(cwd)
    log_file = os.path.join(log_dir, f"{session_id}.log")

    now = datetime.now().strftime("%H:%M:%S")
    lines = [f"  {now} 👤 USER"]
    for ln in truncate(prompt, MAX_PROMPT).splitlines():
        lines.append(f"    {ln}")
    lines.append("")

    with open(log_file, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
