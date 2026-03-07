import json
import os
import importlib.util


def load_session_start():
    spec = importlib.util.spec_from_file_location(
        "session_start",
        os.path.join(os.path.dirname(__file__), "..", "hooks", "session_start.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


session_start = load_session_start()

ENTRY = ".claude/logs"


class TestEnsureGitignore:
    def test_creates_gitignore_if_missing(self, tmp_path):
        session_start.ensure_gitignore(str(tmp_path))
        gitignore = tmp_path / ".gitignore"
        assert gitignore.exists()
        assert ENTRY in gitignore.read_text(encoding="utf-8")

    def test_appends_to_existing_gitignore(self, tmp_path):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("node_modules\n", encoding="utf-8")
        session_start.ensure_gitignore(str(tmp_path))
        content = gitignore.read_text(encoding="utf-8")
        assert "node_modules" in content
        assert ENTRY in content

    def test_no_duplicate_entry(self, tmp_path):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text(f"{ENTRY}\n", encoding="utf-8")
        session_start.ensure_gitignore(str(tmp_path))
        content = gitignore.read_text(encoding="utf-8")
        assert content.count(ENTRY) == 1


class TestWriteSessionBanner:
    def test_writes_banner(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_start, "get_git_branch", lambda cwd: "main")
        session_start.write_session_banner(str(tmp_path), "sess-banner", str(tmp_path))
        log_file = tmp_path / ".claude" / "logs" / "sess-banner.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "SESSION START" in content
        assert "[main]" in content
        assert tmp_path.name in content

    def test_banner_contains_timestamp(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_start, "get_git_branch", lambda cwd: "feat")
        session_start.write_session_banner(str(tmp_path), "sess-ts", str(tmp_path))
        content = (tmp_path / ".claude" / "logs" / "sess-ts.log").read_text(
            encoding="utf-8"
        )
        import re

        assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", content)


class TestMain:
    def test_main_runs_without_error(self, tmp_path, monkeypatch):
        payload = json.dumps({"cwd": str(tmp_path), "session_id": "sess-main"})
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        monkeypatch.setattr(session_start, "get_git_root", lambda cwd: cwd)
        monkeypatch.setattr(session_start, "get_git_branch", lambda cwd: "main")
        session_start.main()
        assert (tmp_path / ".gitignore").exists()

    def test_main_writes_banner(self, tmp_path, monkeypatch):
        payload = json.dumps({"cwd": str(tmp_path), "session_id": "sess-main2"})
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(payload))
        monkeypatch.setattr(session_start, "get_git_root", lambda cwd: cwd)
        monkeypatch.setattr(session_start, "get_git_branch", lambda cwd: "dev")
        session_start.main()
        log_file = tmp_path / ".claude" / "logs" / "sess-main2.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "SESSION START" in content
        assert "[dev]" in content
