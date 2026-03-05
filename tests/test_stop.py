import json
import os
import importlib.util

import pytest


def load_stop():
    spec = importlib.util.spec_from_file_location(
        "stop", os.path.join(os.path.dirname(__file__), "..", "hooks", "stop.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


stop = load_stop()


class TestTruncate:
    def test_short_string_unchanged(self):
        assert stop.truncate("hello", 10) == "hello"

    def test_long_string_truncated(self):
        result = stop.truncate("a" * 100, 10)
        assert result == "a" * 10 + "..."

    def test_exact_length_unchanged(self):
        assert stop.truncate("a" * 10, 10) == "a" * 10

    def test_strips_whitespace(self):
        assert stop.truncate("  hi  ", 10) == "hi"


class TestLoadSaveState:
    def test_load_missing_file_returns_empty(self, tmp_path):
        state = stop.load_state(str(tmp_path / "missing.json"))
        assert state == {}

    def test_save_and_load_roundtrip(self, tmp_path):
        path = str(tmp_path / "state.json")
        data = {"session-abc": 42}
        stop.save_state(path, data)
        assert stop.load_state(path) == data

    def test_load_invalid_json_returns_empty(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("not json", encoding="utf-8")
        assert stop.load_state(str(path)) == {}


class TestGetLogDir:
    def test_creates_directory(self, tmp_path):
        log_dir = stop.get_log_dir(str(tmp_path))
        assert os.path.isdir(log_dir)

    def test_returns_claude_logs_path(self, tmp_path):
        log_dir = stop.get_log_dir(str(tmp_path))
        assert log_dir.endswith(os.path.join(".claude", "logs"))


class TestMain:
    def test_exits_cleanly_without_transcript(self, tmp_path, monkeypatch):
        payload = json.dumps(
            {"cwd": str(tmp_path), "session_id": "s1", "transcript_path": ""}
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        with pytest.raises(SystemExit) as exc:
            stop.main()
        assert exc.value.code == 0

    def test_writes_session_log(self, tmp_path, monkeypatch):
        transcript = tmp_path / "transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "type": "assistant",
                    "message": {"content": [{"type": "text", "text": "Hello!"}]},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "test-session",
                "transcript_path": str(transcript),
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        stop.main()

        log_file = tmp_path / ".claude" / "logs" / "test-session.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "Hello!" in content

    def test_writes_user_prompt(self, tmp_path, monkeypatch):
        transcript = tmp_path / "transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "type": "user",
                    "message": {"content": [{"type": "text", "text": "Hello Claude!"}]},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-user",
                "transcript_path": str(transcript),
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        stop.main()

        content = (tmp_path / ".claude" / "logs" / "sess-user.log").read_text(
            encoding="utf-8"
        )
        assert "👤 USER" in content
        assert "Hello Claude!" in content

    def test_user_and_assistant_in_order(self, tmp_path, monkeypatch):
        transcript = tmp_path / "transcript.jsonl"
        lines = [
            json.dumps(
                {
                    "type": "user",
                    "message": {"content": [{"type": "text", "text": "My question"}]},
                }
            ),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {"content": [{"type": "text", "text": "My answer"}]},
                }
            ),
        ]
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-order",
                "transcript_path": str(transcript),
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        stop.main()

        content = (tmp_path / ".claude" / "logs" / "sess-order.log").read_text(
            encoding="utf-8"
        )
        assert content.index("My question") < content.index("My answer")

    def test_writes_user_prompt_string_content(self, tmp_path, monkeypatch):
        # user messages where content is a plain string (not a list of blocks)
        transcript = tmp_path / "transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "type": "user",
                    "message": {"content": "Hello plain string!"},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-struser",
                "transcript_path": str(transcript),
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        stop.main()

        content = (tmp_path / ".claude" / "logs" / "sess-struser.log").read_text(
            encoding="utf-8"
        )
        assert "👤 USER" in content
        assert "Hello plain string!" in content

    def test_user_tool_result_blocks_ignored(self, tmp_path, monkeypatch):
        # user messages with tool_result blocks (not text) should not produce USER entries
        transcript = tmp_path / "transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "type": "user",
                    "message": {
                        "content": [{"type": "tool_result", "content": "some output"}]
                    },
                }
            )
            + "\n",
            encoding="utf-8",
        )
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-toolresult",
                "transcript_path": str(transcript),
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        stop.main()

        log_file = tmp_path / ".claude" / "logs" / "sess-toolresult.log"
        assert not log_file.exists()
