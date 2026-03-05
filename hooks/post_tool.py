#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hook: PostToolUse - Records every tool execution with context-specific details."""

import json
import os
import subprocess
import sys
from datetime import datetime

# Max length for detail/result strings
MAX_DETAIL = 2000
MAX_RESULT = 300


def get_log_dir(cwd: str) -> str:
    """Resolve project root via git, then return .claude/logs/ path."""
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


def truncate(s: str, max_len: int = MAX_DETAIL) -> str:
    s = s.strip().replace("\n", " ")
    return s[:max_len] + "..." if len(s) > max_len else s


def rel_path(path: str, cwd: str) -> str:
    """Return path relative to cwd if possible, else basename."""
    try:
        return os.path.relpath(path, cwd)
    except ValueError:
        return os.path.basename(path)


def extract_detail(tool_name: str, tool_input: dict, cwd: str = "") -> str:
    """Extract the most relevant detail for each tool type."""

    if tool_name in ("Read", "Write", "Edit"):
        path = tool_input.get("file_path", "")
        if not path:
            return ""
        return rel_path(path, cwd) if cwd else os.path.basename(path)

    if tool_name == "Bash":
        return truncate(tool_input.get("command", ""))

    if tool_name == "Grep":
        pattern = tool_input.get("pattern", "")
        path = tool_input.get("path", "")
        glob = tool_input.get("glob", "")
        detail = f'"{pattern}"'
        if path:
            detail += f" in {rel_path(path, cwd) if cwd else os.path.basename(path)}"
        if glob:
            detail += f" ({glob})"
        return truncate(detail)

    if tool_name == "Glob":
        return truncate(tool_input.get("pattern", ""))

    if tool_name == "Agent":
        desc = tool_input.get("description", "")
        prompt = tool_input.get("prompt", "")
        return truncate(desc or prompt)

    if tool_name == "Skill":
        return truncate(tool_input.get("skill", ""))

    if tool_name == "WebFetch":
        return truncate(tool_input.get("url", ""))

    if tool_name == "WebSearch":
        return truncate(tool_input.get("query", ""))

    if tool_name == "NotebookEdit":
        path = tool_input.get("notebook_path", "")
        if not path:
            return ""
        return rel_path(path, cwd) if cwd else os.path.basename(path)

    if tool_name == "AskUserQuestion":
        questions = tool_input.get("questions", [])
        if questions:
            return truncate(questions[0].get("question", ""))
        return ""

    # MCP tools and others: include tool name + input keys
    if tool_input:
        keys = list(tool_input.keys())[:3]
        return f"{tool_name}({', '.join(keys)})"

    return tool_name


def extract_result(tool_name: str, tool_response) -> str:
    """Extract a brief result summary from the tool response."""
    if tool_response is None:
        return ""

    if isinstance(tool_response, dict):
        if tool_name == "Bash":
            exit_code = tool_response.get("exit_code")
            output = (tool_response.get("output") or "").strip()
            error = (tool_response.get("error") or "").strip()
            parts = []
            if exit_code is not None:
                parts.append(f"exit={exit_code}")
            preview = output or error
            if preview:
                first_line = preview.split("\n")[0]
                parts.append(
                    first_line[:100] + ("..." if len(first_line) > 100 else "")
                )
            return " | ".join(parts)
        return truncate(json.dumps(tool_response, ensure_ascii=False), MAX_RESULT)

    if isinstance(tool_response, str):
        lines = tool_response.strip().split("\n")
        line_count = len(lines)
        first_line = lines[0] if lines else ""
        preview = first_line[:100] + ("..." if len(first_line) > 100 else "")
        if line_count > 1:
            return f"{preview} (+{line_count - 1} lines)"
        return preview

    return truncate(str(tool_response), MAX_RESULT)


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd", os.getcwd())
    session_id = data.get("session_id", "") or "unknown"

    tool_name = data.get("tool_name", "Unknown")
    tool_input = data.get("tool_input", {})
    tool_response = data.get("tool_response")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    detail = extract_detail(tool_name, tool_input, cwd)
    result = extract_result(tool_name, tool_response)

    log_file = os.path.join(get_log_dir(cwd), f"{session_id}.log")

    parts = [f"  {now} [{tool_name}]"]
    if detail:
        parts.append(detail)
    if result:
        parts.append(f"→ {result}")
    line = " ".join(parts) + "\n"

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line)


if __name__ == "__main__":
    main()
