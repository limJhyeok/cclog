# cclog

A Claude Code plugin that automatically logs assistant responses and thinking blocks per session.

## Features

- **Per-session logs** — each Claude Code session gets its own log file (`{session_id}.log`) under `.claude/logs/`
- **Thinking & response capture** — records both `<thinking>` blocks and text responses from the transcript on every `Stop` event
- **Auto `.gitignore`** — on session start, automatically adds `.claude/logs` to your repo's `.gitignore` if not already present

## How It Works

| Hook | Trigger | Action |
|------|---------|--------|
| `SessionStart` | Session begins | Adds `.claude/logs` to `.gitignore` |
| `Stop` | Assistant finishes a response | Appends thinking/response to `.claude/logs/{session_id}.log` |

### Log format

```
  14:23:01 🧠 THINKING
    Considering the best approach...

  14:23:01 💬 RESPONSE
    Here is the solution...
```

## Installation

Requires [Claude Code](https://docs.anthropic.com/claude-code) and [uv](https://github.com/astral-sh/uv).

Inside Claude Code, add this repository as a plugin marketplace and install the plugin:

```
/plugin marketplace add limJhyeok/cclog
/plugin install cclog@cclog
```

Restart Claude Code to activate the hooks. Logs are written to `.claude/logs/` in your project.

### Local install (for development)

```bash
git clone https://github.com/limJhyeok/cclog
```

```
/plugin marketplace add /path/to/cclog
/plugin install cclog@cclog
```

### Update / Uninstall

```
/plugin marketplace update cclog
/plugin uninstall cclog@cclog
```

## Development

```bash
# Install dependencies (requires uv)
uv sync --dev

# Run tests
uv run pytest tests/ -v
```

## Project Structure

```
cclog/
├── hooks/
│   ├── hooks.json          # Hook event configuration
│   ├── session_start.py    # SessionStart hook
│   └── stop.py             # Stop hook
├── tests/
│   ├── conftest.py
│   ├── test_session_start.py
│   └── test_stop.py
├── .claude-plugin/
│   └── plugin.json         # Plugin metadata
└── pyproject.toml
```
