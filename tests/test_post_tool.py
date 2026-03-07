import io
import json
import os
import importlib.util


def load_post_tool():
    spec = importlib.util.spec_from_file_location(
        "post_tool",
        os.path.join(os.path.dirname(__file__), "..", "hooks", "post_tool.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


post_tool = load_post_tool()


class TestTruncate:
    def test_short_string_unchanged(self):
        assert post_tool.truncate("hello", 10) == "hello"

    def test_long_string_truncated(self):
        assert post_tool.truncate("a" * 100, 10) == "a" * 10 + "..."

    def test_exact_length_unchanged(self):
        assert post_tool.truncate("a" * 10, 10) == "a" * 10

    def test_strips_whitespace(self):
        assert post_tool.truncate("  hi  ", 10) == "hi"

    def test_newlines_replaced_with_space(self):
        assert post_tool.truncate("a\nb", 10) == "a b"


class TestRelPath:
    def test_child_path(self, tmp_path):
        path = str(tmp_path / "src" / "main.py")
        assert post_tool.rel_path(path, str(tmp_path)) == os.path.join("src", "main.py")

    def test_same_dir(self, tmp_path):
        path = str(tmp_path / "file.py")
        assert post_tool.rel_path(path, str(tmp_path)) == "file.py"


class TestExtractDetail:
    def test_read_relative_path(self, tmp_path):
        path = str(tmp_path / "src" / "app.py")
        result = post_tool.extract_detail("Read", {"file_path": path}, str(tmp_path))
        assert result == os.path.join("src", "app.py")

    def test_write_relative_path(self, tmp_path):
        path = str(tmp_path / "out.txt")
        result = post_tool.extract_detail("Write", {"file_path": path}, str(tmp_path))
        assert result == "out.txt"

    def test_edit_empty_path(self):
        assert post_tool.extract_detail("Edit", {"file_path": ""}) == ""

    def test_file_tools_no_cwd_uses_basename(self):
        result = post_tool.extract_detail(
            "Read", {"file_path": "/some/deep/path/file.py"}
        )
        assert result == "file.py"

    def test_bash_command(self):
        assert post_tool.extract_detail("Bash", {"command": "ls -la"}) == "ls -la"

    def test_bash_long_command_truncated(self):
        cmd = "echo " + "x" * 3000
        result = post_tool.extract_detail("Bash", {"command": cmd})
        assert result.endswith("...")
        assert len(result) == post_tool.MAX_DETAIL + 3

    def test_grep_pattern_only(self):
        assert post_tool.extract_detail("Grep", {"pattern": "foo"}) == '"foo"'

    def test_grep_with_path(self, tmp_path):
        path = str(tmp_path / "src" / "main.py")
        result = post_tool.extract_detail(
            "Grep", {"pattern": "bar", "path": path}, str(tmp_path)
        )
        assert '"bar"' in result
        assert "main.py" in result

    def test_grep_with_glob(self):
        result = post_tool.extract_detail("Grep", {"pattern": "fn", "glob": "*.py"})
        assert '"fn"' in result
        assert "*.py" in result

    def test_glob_pattern(self):
        assert post_tool.extract_detail("Glob", {"pattern": "**/*.ts"}) == "**/*.ts"

    def test_agent_uses_description(self):
        result = post_tool.extract_detail(
            "Agent", {"description": "Search codebase", "prompt": "..."}
        )
        assert result == "Search codebase"

    def test_agent_falls_back_to_prompt(self):
        result = post_tool.extract_detail(
            "Agent", {"description": "", "prompt": "Do something"}
        )
        assert result == "Do something"

    def test_agent_full_prompt_not_pre_sliced(self):
        long_prompt = "x" * 3000
        result = post_tool.extract_detail(
            "Agent", {"description": "", "prompt": long_prompt}
        )
        assert result.endswith("...")
        assert len(result) == post_tool.MAX_DETAIL + 3

    def test_skill(self):
        assert post_tool.extract_detail("Skill", {"skill": "commit"}) == "commit"

    def test_webfetch(self):
        assert (
            post_tool.extract_detail("WebFetch", {"url": "https://example.com"})
            == "https://example.com"
        )

    def test_websearch(self):
        assert (
            post_tool.extract_detail("WebSearch", {"query": "pytest docs"})
            == "pytest docs"
        )

    def test_notebookedit_relative_path(self, tmp_path):
        path = str(tmp_path / "notebook.ipynb")
        result = post_tool.extract_detail(
            "NotebookEdit", {"notebook_path": path}, str(tmp_path)
        )
        assert result == "notebook.ipynb"

    def test_notebookedit_empty_path(self):
        assert post_tool.extract_detail("NotebookEdit", {"notebook_path": ""}) == ""

    def test_askuserquestion(self):
        questions = [
            {
                "question": "What is your name?",
                "header": "Name",
                "options": [],
                "multiSelect": False,
            }
        ]
        result = post_tool.extract_detail("AskUserQuestion", {"questions": questions})
        assert result == "What is your name?"

    def test_askuserquestion_empty_list(self):
        assert post_tool.extract_detail("AskUserQuestion", {"questions": []}) == ""

    def test_unknown_tool_with_input(self):
        result = post_tool.extract_detail("UnknownTool", {"foo": 1, "bar": 2})
        assert "UnknownTool" in result
        assert "foo" in result
        assert "bar" in result

    def test_unknown_tool_no_input(self):
        assert post_tool.extract_detail("UnknownTool", {}) == "UnknownTool"

    def test_mcp_tool_includes_name(self):
        result = post_tool.extract_detail(
            "mcp__ide__getDiagnostics", {"uri": "file:///main.py"}
        )
        assert result == "mcp__ide__getDiagnostics(uri)"

    def test_task_name_not_matched(self):
        # "Task" is NOT a valid tool name; "Agent" is correct
        result = post_tool.extract_detail("Task", {"description": "do stuff"})
        # Falls through to unknown-tool branch (shows keys)
        assert "description" in result

    def test_agent_is_matched(self):
        result = post_tool.extract_detail("Agent", {"description": "explore repo"})
        assert result == "explore repo"


class TestExtractResult:
    def test_none_returns_empty(self):
        assert post_tool.extract_result("Bash", None) == ""

    def test_bash_exit_and_output(self):
        result = post_tool.extract_result(
            "Bash", {"exit_code": 0, "output": "ok", "error": ""}
        )
        assert "exit=0" in result
        assert "ok" in result

    def test_bash_nonzero_exit_uses_error(self):
        result = post_tool.extract_result(
            "Bash", {"exit_code": 1, "output": "", "error": "not found"}
        )
        assert "exit=1" in result
        assert "not found" in result

    def test_bash_no_output(self):
        result = post_tool.extract_result(
            "Bash", {"exit_code": 0, "output": "", "error": ""}
        )
        assert result == "exit=0"

    def test_bash_long_output_truncated(self):
        long_line = "x" * 200
        result = post_tool.extract_result(
            "Bash", {"exit_code": 0, "output": long_line, "error": ""}
        )
        assert "exit=0" in result
        assert "..." in result

    def test_string_single_line(self):
        assert post_tool.extract_result("Read", "hello world") == "hello world"

    def test_string_multiline_shows_count(self):
        result = post_tool.extract_result("Read", "line1\nline2\nline3")
        assert "line1" in result
        assert "+2 lines" in result

    def test_string_single_long_line_truncated(self):
        result = post_tool.extract_result("Read", "x" * 200)
        assert result.endswith("...")
        assert len(result) == 103  # 100 + "..."

    def test_string_multiline_long_first_line(self):
        first = "x" * 200
        result = post_tool.extract_result("Read", first + "\nline2")
        assert "..." in result
        assert "+1 lines" in result

    def test_dict_generic(self):
        result = post_tool.extract_result("SomeTool", {"key": "value"})
        assert "key" in result

    def test_empty_string(self):
        assert post_tool.extract_result("Read", "") == ""


class TestGetLogDir:
    def test_creates_directory(self, tmp_path):
        log_dir = post_tool.get_log_dir(str(tmp_path))
        assert os.path.isdir(log_dir)

    def test_returns_claude_logs_path(self, tmp_path):
        log_dir = post_tool.get_log_dir(str(tmp_path))
        assert log_dir.endswith(os.path.join(".claude", "logs"))


class TestMain:
    def _run(self, monkeypatch, payload: dict):
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
        post_tool.main()

    def test_writes_log_file(self, tmp_path, monkeypatch):
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-001",
                "tool_name": "Bash",
                "tool_input": {"command": "echo hello"},
                "tool_response": {"exit_code": 0, "output": "hello", "error": ""},
            },
        )
        log_file = tmp_path / ".claude" / "logs" / "sess-001.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "[Bash]" in content
        assert "echo hello" in content

    def test_log_contains_result_arrow(self, tmp_path, monkeypatch):
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-002",
                "tool_name": "Bash",
                "tool_input": {"command": "ls"},
                "tool_response": {"exit_code": 0, "output": "file.txt", "error": ""},
            },
        )
        content = (tmp_path / ".claude" / "logs" / "sess-002.log").read_text(
            encoding="utf-8"
        )
        assert "→" in content
        assert "exit=0" in content

    def test_appends_multiple_entries(self, tmp_path, monkeypatch):
        for _ in range(3):
            self._run(
                monkeypatch,
                {
                    "cwd": str(tmp_path),
                    "session_id": "sess-003",
                    "tool_name": "Read",
                    "tool_input": {"file_path": "/some/file.py"},
                    "tool_response": None,
                },
            )
        content = (tmp_path / ".claude" / "logs" / "sess-003.log").read_text(
            encoding="utf-8"
        )
        assert content.count("[Read]") == 3

    def test_empty_session_id_uses_unknown(self, tmp_path, monkeypatch):
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "",
                "tool_name": "Glob",
                "tool_input": {"pattern": "*.py"},
                "tool_response": None,
            },
        )
        assert (tmp_path / ".claude" / "logs" / "unknown.log").exists()

    def test_read_shows_relative_path(self, tmp_path, monkeypatch):
        path = str(tmp_path / "src" / "main.py")
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-004",
                "tool_name": "Read",
                "tool_input": {"file_path": path},
                "tool_response": None,
            },
        )
        content = (tmp_path / ".claude" / "logs" / "sess-004.log").read_text(
            encoding="utf-8"
        )
        assert os.path.join("src", "main.py") in content

    def test_timestamp_format(self, tmp_path, monkeypatch):
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-005",
                "tool_name": "Glob",
                "tool_input": {"pattern": "*.py"},
                "tool_response": None,
            },
        )
        content = (tmp_path / ".claude" / "logs" / "sess-005.log").read_text(
            encoding="utf-8"
        )
        # Timestamp format: YYYY-MM-DD HH:MM:SS
        import re

        assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", content)

    def test_no_result_section_when_response_none(self, tmp_path, monkeypatch):
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-006",
                "tool_name": "Glob",
                "tool_input": {"pattern": "*.py"},
                "tool_response": None,
            },
        )
        content = (tmp_path / ".claude" / "logs" / "sess-006.log").read_text(
            encoding="utf-8"
        )
        assert "→" not in content

    def test_flushes_transcript_before_tool_entry(self, tmp_path, monkeypatch):
        # Create a transcript with a thinking block followed by a tool_use
        transcript = tmp_path / "transcript.jsonl"
        lines = [
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "content": [{"type": "thinking", "thinking": "Let me think..."}]
                    },
                }
            ),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "content": [
                            {
                                "type": "tool_use",
                                "id": "t1",
                                "name": "Bash",
                                "input": {},
                            }
                        ]
                    },
                }
            ),
        ]
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-flush",
                "tool_name": "Bash",
                "tool_input": {"command": "echo hi"},
                "tool_response": {"exit_code": 0, "output": "hi", "error": ""},
                "transcript_path": str(transcript),
            },
        )
        content = (tmp_path / ".claude" / "logs" / "sess-flush.log").read_text(
            encoding="utf-8"
        )
        # Thinking should appear BEFORE the tool entry
        assert "THINKING" in content
        assert "Let me think..." in content
        assert content.index("THINKING") < content.index("[Bash]")

    def test_transcript_state_shared_with_stop(self, tmp_path, monkeypatch):
        # After PostToolUse flushes transcript, Stop should not re-process same lines
        transcript = tmp_path / "transcript.jsonl"
        lines = [
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "content": [{"type": "thinking", "thinking": "First thought"}]
                    },
                }
            ),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "content": [
                            {
                                "type": "tool_use",
                                "id": "t1",
                                "name": "Bash",
                                "input": {},
                            }
                        ]
                    },
                }
            ),
        ]
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")

        # Run PostToolUse — flushes transcript
        self._run(
            monkeypatch,
            {
                "cwd": str(tmp_path),
                "session_id": "sess-shared",
                "tool_name": "Bash",
                "tool_input": {"command": "echo hi"},
                "tool_response": None,
                "transcript_path": str(transcript),
            },
        )

        # Verify state file was updated
        state_file = tmp_path / ".claude" / "logs" / ".transcript-state.json"
        assert state_file.exists()
        state = json.loads(state_file.read_text(encoding="utf-8"))
        assert state["sess-shared"] == 2  # processed 2 lines
