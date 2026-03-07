import json
import os
import importlib.util
from datetime import datetime


def load_session_end():
    spec = importlib.util.spec_from_file_location(
        "session_end",
        os.path.join(os.path.dirname(__file__), "..", "hooks", "session_end.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


se = load_session_end()


class TestFormatDuration:
    def test_zero(self):
        assert se.format_duration(0) == ""

    def test_seconds_only(self):
        assert se.format_duration(45) == " (45s)"

    def test_minutes_and_seconds(self):
        assert se.format_duration(125) == " (2m 5s)"


class TestFormatDurationLong:
    def test_zero(self):
        assert se.format_duration_long(0) == "unknown"

    def test_seconds_only(self):
        assert se.format_duration_long(30) == "30s"

    def test_minutes_and_seconds(self):
        assert se.format_duration_long(90) == "1m 30s"


class TestExtractFiles:
    def test_file_tools(self):
        details = [
            ("Read", "src/main.py"),
            ("Edit", "src/main.py"),
            ("Write", "src/new.py"),
        ]
        files = se.extract_files(details)
        assert files["src/main.py"] == 2
        assert files["src/new.py"] == 1

    def test_grep_in_pattern(self):
        details = [("Grep", '"pattern" in src/utils.py')]
        files = se.extract_files(details)
        assert files["src/utils.py"] == 1

    def test_ignores_other_tools(self):
        details = [("Bash", "ls -la")]
        files = se.extract_files(details)
        assert len(files) == 0


class TestExtractEditedExtensions:
    def test_counts_extensions(self):
        details = [
            ("Edit", "src/main.py"),
            ("Write", "src/app.py"),
            ("Edit", "index.html"),
        ]
        exts = se.extract_edited_extensions(details)
        assert exts[".py"] == 2
        assert exts[".html"] == 1

    def test_ignores_read(self):
        details = [("Read", "src/main.py")]
        exts = se.extract_edited_extensions(details)
        assert len(exts) == 0


class TestRecommendSkills:
    def test_empty_tools(self):
        assert se.recommend_skills([], []) == []

    def test_python_heavy(self):
        tools = ["Edit"] * 5
        details = [("Edit", f"file{i}.py") for i in range(5)]
        recs = se.recommend_skills(tools, details)
        assert any("/python-review" in r for r in recs)

    def test_bash_heavy(self):
        tools = ["Bash"] * 4 + ["Read"]
        details = [("Bash", "cmd")] * 4 + [("Read", "f.txt")]
        recs = se.recommend_skills(tools, details)
        assert any("/systematic-debugging" in r for r in recs)

    def test_exploration_heavy(self):
        tools = ["Read"] * 8 + ["Grep"] * 3 + ["Edit"]
        details = [(t, "f") for t in tools]
        recs = se.recommend_skills(tools, details)
        assert any("/plan" in r for r in recs)


class TestParseSessionLog:
    def test_empty_file(self, tmp_path):
        log = tmp_path / "test.log"
        log.write_text("", encoding="utf-8")
        assert se.parse_session_log(str(log)) == {}

    def test_missing_file(self, tmp_path):
        assert se.parse_session_log(str(tmp_path / "missing.log")) == {}

    def test_parses_prompts_and_tools(self, tmp_path):
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S")
        hms = now.strftime("%H:%M:%S")
        log = tmp_path / "test.log"
        log.write_text(
            f"\n━━━ SESSION START {ts} [main] myproject ━━━\n"
            f"  {hms} 👤 USER\n"
            f"    hello\n"
            f"\n"
            f"  {ts} [Read] src/main.py\n"
            f"  {ts} [Edit] src/main.py → ok\n"
            f"  {hms} 🧠 THINKING\n"
            f"    some thought\n"
            f"  {hms} 💬 RESPONSE\n"
            f"    some response\n",
            encoding="utf-8",
        )
        session = se.parse_session_log(str(log))
        assert session["prompts"] == 1
        assert session["tools"] == ["Read", "Edit"]
        assert session["has_thinking"] is True
        assert session["has_response"] is True
        assert session["duration"] >= 0


class TestWriteSessionEnd:
    def test_writes_banner(self, tmp_path):
        log = tmp_path / "test.log"
        log.write_text("", encoding="utf-8")
        session = {
            "duration": 120,
            "prompts": 3,
            "tools": ["Read", "Read", "Edit"],
            "tool_details": [
                ("Read", "src/main.py"),
                ("Read", "src/main.py"),
                ("Edit", "src/main.py"),
            ],
        }
        se.write_session_end(str(log), "prompt_input_exit", session)
        content = log.read_text(encoding="utf-8")
        assert "SESSION END" in content
        assert "[user exit]" in content
        assert "duration: 2m 0s" in content
        assert "prompts: 3" in content
        assert "tools: 3" in content
        assert "src/main.py(3)" in content

    def test_unknown_reason(self, tmp_path):
        log = tmp_path / "test.log"
        log.write_text("", encoding="utf-8")
        session = {"duration": 10, "prompts": 1, "tools": [], "tool_details": []}
        se.write_session_end(str(log), "something_new", session)
        content = log.read_text(encoding="utf-8")
        assert "[ended]" in content


class TestMain:
    def test_writes_session_end(self, tmp_path, monkeypatch):
        # Create a session log with a SESSION START
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S")
        hms = now.strftime("%H:%M:%S")
        log_dir = tmp_path / ".claude" / "logs"
        log_dir.mkdir(parents=True)
        log_file = log_dir / "sess-1.log"
        log_file.write_text(
            f"\n━━━ SESSION START {ts} [main] myproject ━━━\n"
            f"  {hms} 👤 USER\n"
            f"    do something\n"
            f"\n"
            f"  {ts} [Read] src/main.py\n",
            encoding="utf-8",
        )

        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-1",
                "transcript_path": "",
                "reason": "prompt_input_exit",
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        se.main()

        content = log_file.read_text(encoding="utf-8")
        assert "SESSION END" in content
        assert "[user exit]" in content

    def test_flushes_transcript_before_end(self, tmp_path, monkeypatch):
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S")
        log_dir = tmp_path / ".claude" / "logs"
        log_dir.mkdir(parents=True)
        log_file = log_dir / "sess-2.log"
        log_file.write_text(
            f"\n━━━ SESSION START {ts} [main] myproject ━━━\n",
            encoding="utf-8",
        )

        # Create transcript with unflushed assistant entry
        transcript = tmp_path / "transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "type": "assistant",
                    "message": {"content": [{"type": "text", "text": "Final answer"}]},
                }
            )
            + "\n",
            encoding="utf-8",
        )

        payload = json.dumps(
            {
                "cwd": str(tmp_path),
                "session_id": "sess-2",
                "transcript_path": str(transcript),
                "reason": "clear",
            }
        )
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        se.main()

        content = log_file.read_text(encoding="utf-8")
        # Transcript should be flushed before SESSION END
        assert "Final answer" in content
        assert "SESSION END" in content
        # Ensure RESPONSE appears before SESSION END
        resp_pos = content.index("RESPONSE")
        end_pos = content.index("SESSION END")
        assert resp_pos < end_pos
