#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: Stop - Records user prompts, Claude's thinking blocks and text responses from transcript."""

import json
import os
import subprocess
import sys
from datetime import datetime


MAX_THINKING = 2000
MAX_RESPONSE = 2000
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


def load_state(state_file: str) -> dict:
    if os.path.exists(state_file):
        try:
            with open(state_file, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_state(state_file: str, state: dict):
    with open(state_file, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)


def truncate(s: str, max_len: int) -> str:
    s = s.strip()
    return s[:max_len] + "..." if len(s) > max_len else s


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    session_id = data.get("session_id", "")
    transcript_path = data.get("transcript_path", "")

    if not transcript_path or not os.path.exists(transcript_path):
        sys.exit(0)

    log_dir = get_log_dir(cwd)
    state_file = os.path.join(log_dir, ".transcript-state.json")
    responses_log = os.path.join(log_dir, f"{session_id}.log")

    state = load_state(state_file)
    last_line = state.get(session_id, 0)

    # Collect new entries in order since last Stop
    # Each item: ("user", [texts]) | ("assistant", [thinkings], [texts])
    ordered_entries = []
    new_last_line = last_line

    with open(transcript_path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i < last_line:
                continue
            new_last_line = i + 1
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except Exception:
                continue

            entry_type = entry.get("type")
            content = entry.get("message", {}).get("content", [])

            if entry_type == "user":
                if isinstance(content, str):
                    texts = [content] if content.strip() else []
                else:
                    texts = [
                        b.get("text", "")
                        for b in content
                        if isinstance(b, dict) and b.get("type") == "text"
                    ]
                    texts = [t for t in texts if t]
                if texts:
                    ordered_entries.append(("user", texts))

            elif entry_type == "assistant":
                thinkings, texts = [], []
                for block in content:
                    bt = block.get("type")
                    if bt == "thinking":
                        thinkings.append(block.get("thinking", ""))
                    elif bt == "text":
                        texts.append(block.get("text", ""))
                if thinkings or texts:
                    ordered_entries.append(("assistant", thinkings, texts))

    # Write entries in order
    if ordered_entries:
        now = datetime.now().strftime("%H:%M:%S")
        lines = []

        for entry in ordered_entries:
            if entry[0] == "user":
                for text in entry[1]:
                    lines.append(f"  {now} 👤 USER")
                    for ln in truncate(text, MAX_PROMPT).splitlines():
                        lines.append(f"    {ln}")
                    lines.append("")
            else:
                for thinking in entry[1]:
                    lines.append(f"  {now} 🧠 THINKING")
                    for ln in truncate(thinking, MAX_THINKING).splitlines():
                        lines.append(f"    {ln}")
                    lines.append("")
                for text in entry[2]:
                    lines.append(f"  {now} 💬 RESPONSE")
                    for ln in truncate(text, MAX_RESPONSE).splitlines():
                        lines.append(f"    {ln}")
                    lines.append("")

        with open(responses_log, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    state[session_id] = new_last_line
    save_state(state_file, state)


if __name__ == "__main__":
    main()
