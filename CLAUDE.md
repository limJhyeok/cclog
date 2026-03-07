# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
uv sync --dev              # Install dependencies
uv run pytest tests/ -v    # Run all tests
uv run pytest tests/test_stop.py::TestMain::test_writes_session_log -v  # Run a single test
```

## Architecture

cclog is a Claude Code **plugin** that logs session activity to `.claude/logs/{session_id}.log`. It uses Claude Code's hook system — each hook is a standalone Python script (no external dependencies) that receives JSON on stdin and writes to the shared log file.

### Hook pipeline (execution order during a session)

1. **`SessionStart`** → `session_start.py` — Adds `.claude/logs` to `.gitignore`
2. **`UserPromptSubmit`** → `prompt_submit.py` — Logs the user's prompt (`👤 USER`)
3. **`PostToolUse`** → `post_tool.py` — Logs each tool call with extracted detail and result summary (`[ToolName]`)
4. **`Stop`** → `stop.py` — Parses the transcript JSONL to log assistant thinking (`🧠 THINKING`) and responses (`💬 RESPONSE`). Uses a state file (`.transcript-state.json`) to track which transcript lines have been processed.

### Conventions

- Each hook script uses the `#!/usr/bin/env -S uv run --script` shebang with inline script metadata (PEP 723). Zero external dependencies.
- Common patterns across hooks: `get_log_dir(cwd)` resolves git root then returns `{root}/.claude/logs/`; `truncate(s, max_len)` clips long strings.
- `hooks.json` maps hook events to script commands using `${CLAUDE_PLUGIN_ROOT}` for path resolution.
- Tests load hook modules via `importlib.util.spec_from_file_location` (since hooks aren't packages). The `conftest.py` adds `hooks/` to `sys.path`.
