#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: SessionEnd - Writes session summary banner with stats when session ends."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime


REASON_LABELS = {
    "clear": "cleared",
    "logout": "logout",
    "prompt_input_exit": "user exit",
    "bypass_permissions_disabled": "permissions disabled",
    "other": "ended",
}

MAX_THINKING = 2000
MAX_RESPONSE = 2000

RE_SESSION_START = re.compile(r"SESSION START (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
RE_PROMPT = re.compile(r"^\s+\d{2}:\d{2}:\d{2} .* USER$")
RE_TOOL = re.compile(r"^\s+\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[(\w+)\](.*)$")
RE_THINKING = re.compile(r"^\s+\d{2}:\d{2}:\d{2} .* THINKING$")
RE_RESPONSE = re.compile(r"^\s+\d{2}:\d{2}:\d{2} .* RESPONSE$")
RE_FILE_EXT = re.compile(r"(\S+\.\w+)")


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


def truncate_block(s: str, max_len: int) -> str:
    s = s.strip()
    return s[:max_len] + "..." if len(s) > max_len else s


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


def flush_transcript(log_dir, session_id, transcript_path, log_file):
    """Flush any remaining transcript entries before writing session end."""
    if not transcript_path or not os.path.exists(transcript_path):
        return

    state_file = os.path.join(log_dir, ".transcript-state.json")
    state = load_state(state_file)
    last_line = state.get(session_id, 0)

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

            if entry.get("type") != "assistant":
                continue
            content = entry.get("message", {}).get("content", [])
            thinkings, texts = [], []
            for block in content:
                bt = block.get("type")
                if bt == "thinking":
                    thinkings.append(block.get("thinking", ""))
                elif bt == "text":
                    texts.append(block.get("text", ""))
            if thinkings or texts:
                ordered_entries.append((thinkings, texts))

    if ordered_entries:
        now = datetime.now().strftime("%H:%M:%S")
        lines = []
        for thinkings, texts in ordered_entries:
            for thinking in thinkings:
                lines.append(f"  {now} 🧠 THINKING")
                for ln in truncate_block(thinking, MAX_THINKING).splitlines():
                    lines.append(f"    {ln}")
                lines.append("")
            for text in texts:
                lines.append(f"  {now} 💬 RESPONSE")
                for ln in truncate_block(text, MAX_RESPONSE).splitlines():
                    lines.append(f"    {ln}")
                lines.append("")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    state[session_id] = new_last_line
    save_state(state_file, state)


def format_duration(seconds: float) -> str:
    if not seconds:
        return ""
    mins = int(seconds) // 60
    secs = int(seconds) % 60
    if mins > 0:
        return f" ({mins}m {secs}s)"
    return f" ({secs}s)"


def format_duration_long(seconds: float) -> str:
    if not seconds:
        return "unknown"
    mins = int(seconds) // 60
    secs = int(seconds) % 60
    if mins > 0:
        return f"{mins}m {secs}s"
    return f"{secs}s"


def parse_session_log(log_file: str) -> dict:
    """Parse the session log file to extract stats."""
    if not os.path.exists(log_file):
        return {}

    with open(log_file, encoding="utf-8") as f:
        lines = f.readlines()

    # Find the last SESSION START
    start_time_str = None
    start_idx = -1
    for i in range(len(lines) - 1, -1, -1):
        m = RE_SESSION_START.search(lines[i])
        if m:
            start_time_str = m.group(1)
            start_idx = i
            break

    if start_idx == -1:
        return {}

    prompts = 0
    tools = []
    tool_details = []
    has_thinking = False
    has_response = False

    for line in lines[start_idx + 1 :]:
        if RE_PROMPT.match(line):
            prompts += 1
            continue
        tool_match = RE_TOOL.match(line)
        if tool_match:
            tool_name = tool_match.group(1)
            detail = tool_match.group(2).strip()
            # Strip result portion after arrow
            if " → " in detail:
                detail = detail.split(" → ")[0].strip()
            tools.append(tool_name)
            tool_details.append((tool_name, detail))
            continue
        if RE_THINKING.match(line):
            has_thinking = True
        if RE_RESPONSE.match(line):
            has_response = True

    # Calculate duration
    duration = 0.0
    if start_time_str:
        try:
            start_dt = datetime.strptime(start_time_str, "%Y-%m-%d %H:%M:%S")
            duration = (datetime.now() - start_dt).total_seconds()
        except Exception:
            pass

    return {
        "prompts": prompts,
        "tools": tools,
        "tool_details": tool_details,
        "duration": duration,
        "has_thinking": has_thinking,
        "has_response": has_response,
    }


def extract_files(tool_details: list[tuple[str, str]]) -> Counter:
    files = Counter()
    file_tools = ("Read", "Write", "Edit", "NotebookEdit")
    for tool_name, detail in tool_details:
        if tool_name in file_tools and detail:
            files[detail] += 1
        elif tool_name == "Grep":
            m = re.search(r" in (\S+)", detail)
            if m:
                files[m.group(1)] += 1
    return files


def extract_edited_extensions(tool_details: list[tuple[str, str]]) -> Counter:
    exts = Counter()
    for tool_name, detail in tool_details:
        if tool_name in ("Write", "Edit") and detail:
            m = RE_FILE_EXT.search(detail)
            if m:
                _, ext = os.path.splitext(m.group(1))
                if ext:
                    exts[ext] += 1
    return exts


def recommend_skills(
    tools: list[str], tool_details: list[tuple[str, str]]
) -> list[str]:
    total = len(tools)
    if total == 0:
        return []

    recommendations = []
    tool_counts = Counter(tools)
    edit_exts = extract_edited_extensions(tool_details)

    py_edits = edit_exts.get(".py", 0)
    if py_edits >= 3:
        recommendations.append(f"  /python-review, /tdd — .py edited {py_edits} times")

    bash_count = tool_counts.get("Bash", 0)
    bash_ratio = bash_count / total * 100
    if bash_ratio >= 30:
        recommendations.append(
            f"  /systematic-debugging — Bash ratio {bash_ratio:.0f}% ({bash_count}/{total})"
        )

    html_edits = edit_exts.get(".html", 0) + edit_exts.get(".htm", 0)
    if html_edits >= 2:
        recommendations.append(
            f"  /web-design-guidelines — HTML edited {html_edits} times"
        )

    svelte_edits = edit_exts.get(".svelte", 0)
    if svelte_edits >= 2 and html_edits < 2:
        recommendations.append(
            f"  /web-design-guidelines — Svelte edited {svelte_edits} times"
        )

    test_edits = sum(
        1
        for _, detail in tool_details
        if detail and ("test" in detail.lower() or "spec" in detail.lower())
    )
    if test_edits >= 3 and py_edits < 3:
        recommendations.append(f"  /tdd — test files edited {test_edits} times")

    explore_count = (
        tool_counts.get("Read", 0)
        + tool_counts.get("Grep", 0)
        + tool_counts.get("Glob", 0)
    )
    explore_ratio = explore_count / total * 100
    if explore_ratio >= 70 and total >= 10:
        recommendations.append(
            f"  /plan — exploration ratio {explore_ratio:.0f}% (exploration-heavy session)"
        )

    return recommendations


def write_session_end(log_file: str, reason: str, session: dict):
    """Write the session end banner with summary stats."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    label = REASON_LABELS.get(reason, "ended")
    duration_str = format_duration_long(session.get("duration", 0))

    tools = session.get("tools", [])
    tool_details = session.get("tool_details", [])
    tool_counts = Counter(tools)
    prompts = session.get("prompts", 0)

    lines = []
    lines.append("")
    lines.append(f"━━━ SESSION END {now} [{label}] ━━━")

    # Summary line
    summary_parts = []
    summary_parts.append(f"duration: {duration_str}")
    summary_parts.append(f"prompts: {prompts}")
    summary_parts.append(f"tools: {len(tools)}")
    lines.append("  " + " | ".join(summary_parts))

    # Tool breakdown
    if tool_counts:
        top_tools = tool_counts.most_common(5)
        breakdown = ", ".join(f"{name}({count})" for name, count in top_tools)
        lines.append(f"  tools: {breakdown}")

    # File hotspots
    files = extract_files(tool_details)
    if files:
        top_files = files.most_common(5)
        hotspots = ", ".join(f"{f}({c})" for f, c in top_files)
        lines.append(f"  files: {hotspots}")

    # Skill recommendations
    recs = recommend_skills(tools, tool_details)
    if recs:
        lines.append("  recommended skills:")
        lines.extend(recs)

    lines.append("")

    with open(log_file, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    session_id = data.get("session_id", "")
    transcript_path = data.get("transcript_path", "")
    reason = data.get("reason", "other")

    log_dir = get_log_dir(cwd)
    log_file = os.path.join(log_dir, f"{session_id}.log")

    # Flush any remaining transcript entries
    flush_transcript(log_dir, session_id, transcript_path, log_file)

    # Parse the log to build session stats and write end banner
    session = parse_session_log(log_file)
    write_session_end(log_file, reason, session)


if __name__ == "__main__":
    main()
