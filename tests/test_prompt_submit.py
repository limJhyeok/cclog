import json
import os
import importlib.util

import pytest


def load_prompt_submit():
    spec = importlib.util.spec_from_file_location(
        "prompt_submit",
        os.path.join(os.path.dirname(__file__), "..", "hooks", "prompt_submit.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ps = load_prompt_submit()


class TestTruncate:
    def test_short_string_unchanged(self):
        assert ps.truncate("hello", 10) == "hello"

    def test_long_string_truncated(self):
        result = ps.truncate("a" * 100, 10)
        assert result == "a" * 10 + "..."


class TestMain:
    def test_exits_on_empty_prompt(self, tmp_path, monkeypatch):
        payload = json.dumps({"cwd": str(tmp_path), "session_id": "s1", "prompt": ""})
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        with pytest.raises(SystemExit) as exc:
            ps.main()
        assert exc.value.code == 0

    def test_writes_user_prompt(self, tmp_path, monkeypatch):
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-prompt",
                "prompt": "Hello Claude!",
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        ps.main()

        content = (tmp_path / ".claude" / "logs" / "sess-prompt.log").read_text(
            encoding="utf-8"
        )
        assert "👤 USER" in content
        assert "Hello Claude!" in content

    def test_truncates_long_prompt(self, tmp_path, monkeypatch):
        long_prompt = "x" * 3000
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-trunc",
                "prompt": long_prompt,
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        ps.main()

        content = (tmp_path / ".claude" / "logs" / "sess-trunc.log").read_text(
            encoding="utf-8"
        )
        assert "👤 USER" in content
        assert "..." in content
        assert len(content) < 3000

    def test_multiline_prompt(self, tmp_path, monkeypatch):
        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-multi",
                "prompt": "line one\nline two",
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        ps.main()

        content = (tmp_path / ".claude" / "logs" / "sess-multi.log").read_text(
            encoding="utf-8"
        )
        assert "line one" in content
        assert "line two" in content
