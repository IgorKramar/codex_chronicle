"""Safety and evidence checks only. These tests never launch a Codex session."""

import importlib
import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    return importlib.import_module("real_codex_e2e")


@pytest.fixture
def profile(tmp_path):
    root = tmp_path / "isolated"
    root.mkdir(mode=0o700)
    for name in ("home", "codex"):
        (root / name).mkdir(mode=0o700)
    return root


def test_no_ambient_credentials_or_config(probe, profile, monkeypatch):
    for k in (
        "NOTION_TOKEN",
        "OPENAI_API_KEY",
        "GITHUB_TOKEN",
        "CHRONICLE_WRITE_TOKEN",
        "CHRONICLE_TEST_NOTION_TOKEN_FILE",
        "PYTHONPATH",
        "GIT_DIR",
        "EXTRA_SECRET",
    ):
        monkeypatch.setenv(k, "dummy-canary")
    env = probe.profile_env(profile, profile.parent / "new")
    assert "dummy-canary" not in env.values()
    assert env["CODEX_HOME"] == str(profile / "codex")
    monkeypatch.setenv("CODEX_HOME", str(profile / "codex"))
    with pytest.raises(ValueError):
        probe.profile_env(profile, profile.parent / "new")


def test_no_profile_reuse_and_login_required(probe, profile, tmp_path, monkeypatch):
    def denied(command, **kwargs):
        assert command == ["codex", "login", "status"]
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(probe.subprocess, "run", denied)
    with pytest.raises(ValueError):
        probe.workspace(profile, profile / "new")
    (tmp_path / "occupied").mkdir()
    with pytest.raises(FileExistsError):
        probe.workspace(profile, tmp_path / "occupied")
    with pytest.raises(SystemExit):
        probe.workspace(profile, tmp_path / "new")
    assert json.loads((tmp_path / "new/evidence.json").read_bytes()) == {
        "status": "Blocked",
        "reason": "login_required",
    }


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
def test_reject_shared_profile(probe, profile, tmp_path):
    (profile / "codex").chmod(0o755)
    with pytest.raises(ValueError):
        probe.profile_env(profile, tmp_path / "machine")


def test_cli_stream_requires_actual_citation_and_id(probe):
    key, thread = str(uuid.uuid4()), str(uuid.uuid4())
    start = {"type": "thread.started", "thread_id": thread}
    citation = {"type": "item.completed", "item": {"type": "agent_message", "text": key}}
    command = {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "aggregated_output": key,
            "status": "completed",
            "exit_code": 0,
            "command": "chronicle context --project p",
        },
    }

    def inspect(*lines):
        return probe.stream_info("\n".join(map(json.dumps, lines)), key, "p")

    assert inspect(start, command) == (thread, False, False, True)
    assert inspect(start, citation, command) == (thread, False, False, True)
    assert inspect(start, command, citation) == (thread, True, False, True)
    assert inspect(start, start, command, citation) == (None, False, False, False)
    assert inspect({"type": "thread.started", "thread_id": "--last"}) == (None, False, False, False)


@pytest.mark.parametrize(
    ("cmd", "code", "status", "passed"),
    [
        ("python check.py", 0, "completed", True),
        ("/bin/bash -lc 'python3 check.py'", 0, "completed", True),
        ("python check.py", 1, "completed", False),
        ("python check.py", 0, "failed", False),
        ("echo python check.py", 0, "completed", False),
        ("bash -lc python check.py", 0, "completed", False),
        ("python check.py || true", 0, "completed", False),
        ("python check.py", False, "completed", False),
    ],
)
def test_command_must_match(probe, cmd, code, status, passed):
    stream = [
        {"type": "thread.started", "thread_id": str(uuid.uuid4())},
        {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": cmd,
                "exit_code": code,
                "status": status,
            },
        },
    ]
    assert probe.stream_info("\n".join(map(json.dumps, stream)), None)[2] is passed


def test_wrong_check_or_missing_events_is_not_success(probe, tmp_path):
    path = tmp_path / "check.py"
    path.write_bytes(probe.CHECK + b"\r\n")
    assert probe.verified_check(path)
    path.write_bytes(probe.CHECK + b"\n0")
    assert not probe.verified_check(path)
    result = dict(
        exit_code=0, ended=True, projects=["p"], file_created=True, check_completed=True, missing=[]
    )
    assert probe.complete(result)
    for edit in [
        {"exit_code": 1},
        {"ended": False},
        {"projects": ["p", "q"]},
        {"missing": ["SessionStart"]},
        {"file_created": False},
    ]:
        assert not probe.complete({**result, **edit})


def test_only_marked_empty_notion_root_is_allowed(probe):
    live = importlib.import_module("live_e2e")
    pid = str(uuid.uuid4())
    page = {
        "id": pid,
        "properties": {
            "title": {
                "type": "title",
                "title": [{"plain_text": "CODEX CHRONICLE — Development Observatory"}],
            }
        },
    }
    blocks = []
    mock = SimpleNamespace(call=lambda *a: page, pages=lambda *a: blocks)
    with pytest.raises(ValueError):
        live.verify_sandbox(mock, pid)
    blocks.append({"paragraph": {"rich_text": [{"plain_text": "CHRONICLE-DISPOSABLE-ROOT"}]}})
    live.verify_sandbox(mock, pid)
    blocks.append({"child_database": {}})
    with pytest.raises(ValueError):
        live.verify_sandbox(mock, pid)


@pytest.mark.skipif(os.name != "posix", reason="POSIX fault scenarios")
@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({}, True),
        ({"projects": ["other"]}, False),
        ({"thread": "initial"}, False),
        ({"kinds": ["SessionStart"]}, False),
        ({"kinds": ["PreToolUse"]}, False),
        ({"ended": True}, False),
    ],
)
def test_fault_evidence_must_match_thread_and_project(
    probe, tmp_path, monkeypatch, change, expected
):
    (tmp_path / "check.py").write_bytes(probe.CHECK)
    store = SimpleNamespace(
        events=lambda: [{"session_id": "initial", "kind": "SessionEnd", "event_id": "receipt"}]
    )
    agent = SimpleNamespace(store=store, cfg={})
    monkeypatch.setattr(probe, "prepare", lambda *_: (tmp_path, {}, agent))
    monkeypatch.setattr(probe, "Agent", lambda _: agent)
    threads = iter(("initial", "new", "interrupted", "crashed"))

    def sample(*args, fault=None, resume=None, **kwargs):
        result = dict(
            thread=resume or next(threads),
            signal_requested=fault,
            exit_code=0,
            missing=[],
            ended=not fault,
            projects=["p"],
            cited_prior_source=True,
            check_completed=True,
            resumed=bool(resume),
            kinds=["SessionStart", "PreToolUse", "Checkpoint"],
        )
        if fault == "interrupt":
            result["kinds"].append("Interrupt")
        if fault == "crash":
            result["exit_code"] = -probe.signal.SIGKILL
            result.update(change)
        return result

    monkeypatch.setattr(probe, "turn", sample)
    assert probe.lifecycle(tmp_path, None, True, {}) is expected


@pytest.mark.parametrize("key", ["GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"])
def test_foreign_repository_is_rejected_before_login(probe, profile, tmp_path, monkeypatch, key):
    monkeypatch.setenv(key, "synthetic-other-project")
    with pytest.raises(ValueError, match="repository overrides"):
        probe.workspace(profile, tmp_path / "new")
    assert not (tmp_path / "new").exists()
