"""Tests for taskr."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from taskr import cli
from taskr.models import DEFAULT_PRIORITY, VALID_PRIORITIES, Task
from taskr.storage import Storage


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------


def test_task_defaults():
    t = Task(title="Buy milk")
    assert t.title == "Buy milk"
    assert t.done is False
    assert len(t.id) == 8
    assert t.priority == DEFAULT_PRIORITY == "medium"


def test_task_priority_explicit():
    for prio in VALID_PRIORITIES:
        assert Task(title="t", priority=prio).priority == prio


def test_task_priority_invalid():
    with pytest.raises(ValueError):
        Task(title="t", priority="urgent")


def test_task_priority_rank_order():
    high = Task(title="h", priority="high")
    medium = Task(title="m", priority="medium")
    low = Task(title="l", priority="low")
    assert high.priority_rank < medium.priority_rank < low.priority_rank


def test_task_roundtrip():
    t = Task(title="Write tests", priority="high")
    assert Task.from_dict(t.to_dict()) == t


def test_task_from_dict_legacy_missing_priority():
    legacy = {"id": "abc12345", "title": "Old", "done": False, "created_at": "x"}
    restored = Task.from_dict(legacy)
    assert restored.priority == DEFAULT_PRIORITY


# ---------------------------------------------------------------------------
# Storage tests
# ---------------------------------------------------------------------------


@pytest.fixture()
def storage(tmp_path: Path) -> Storage:
    return Storage(path=tmp_path / "tasks.json")


def test_empty_storage(storage: Storage):
    assert storage.load() == []


def test_add_and_load(storage: Storage):
    task = Task(title="Hello")
    storage.add(task)
    tasks = storage.load()
    assert len(tasks) == 1
    assert tasks[0].title == "Hello"


def test_storage_persists_priority(storage: Storage):
    storage.add(Task(title="High", priority="high"))
    storage.add(Task(title="Low", priority="low"))
    tasks = storage.load()
    assert [t.priority for t in tasks] == ["high", "low"]


def test_storage_persists_priority_on_disk(storage: Storage):
    storage.add(Task(title="High", priority="high"))
    raw = json.loads(storage.path.read_text(encoding="utf-8"))
    assert raw[0]["priority"] == "high"


def test_mark_done(storage: Storage):
    task = Task(title="Do laundry")
    storage.add(task)
    assert storage.mark_done(task.id) is True
    assert storage.load()[0].done is True


def test_mark_done_missing(storage: Storage):
    assert storage.mark_done("notexist") is False


def test_remove(storage: Storage):
    task = Task(title="Delete me")
    storage.add(task)
    assert storage.remove(task.id) is True
    assert storage.load() == []


def test_remove_missing(storage: Storage):
    assert storage.remove("notexist") is False


def test_multiple_tasks_preserved(storage: Storage):
    for i in range(3):
        storage.add(Task(title=f"Task {i}"))
    assert len(storage.load()) == 3


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------


def test_cli_add_with_priority(storage: Storage):
    args = cli.build_parser().parse_args(["add", "Fix prod", "--priority", "high"])
    cli.cmd_add(args, storage)
    tasks = storage.load()
    assert len(tasks) == 1
    assert tasks[0].priority == "high"


def test_cli_add_default_priority(storage: Storage):
    args = cli.build_parser().parse_args(["add", "Update docs"])
    cli.cmd_add(args, storage)
    tasks = storage.load()
    assert tasks[0].priority == "medium"


def test_cli_add_invalid_priority_rejected(capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["add", "T", "--priority", "urgent"])
    err = capsys.readouterr().err
    assert "priority" in err.lower()


def test_cli_list_sorts_by_priority(storage: Storage, capsys):
    cli.cmd_add(cli.build_parser().parse_args(["add", "Low", "--priority", "low"]), storage)
    cli.cmd_add(cli.build_parser().parse_args(["add", "High", "--priority", "high"]), storage)
    cli.cmd_add(cli.build_parser().parse_args(["add", "Mid"]), storage)
    capsys.readouterr()  # discard add output

    cli.cmd_list(cli.build_parser().parse_args(["list"]), storage)
    out = capsys.readouterr().out
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert "[high]" in lines[0] and "High" in lines[0]
    assert "[medium]" in lines[1] and "Mid" in lines[1]
    assert "[low]" in lines[2] and "Low" in lines[2]


def test_cli_list_displays_priority(storage: Storage, capsys):
    cli.cmd_add(cli.build_parser().parse_args(["add", "Task one", "--priority", "high"]), storage)
    capsys.readouterr()  # discard add output
    cli.cmd_list(cli.build_parser().parse_args(["list"]), storage)
    out = capsys.readouterr().out
    assert "[high]" in out


def test_cli_list_empty(storage: Storage, capsys):
    cli.cmd_list(cli.build_parser().parse_args(["list"]), storage)
    out = capsys.readouterr().out
    assert "No tasks yet" in out