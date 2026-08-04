"""Tests for taskr."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import pytest

from taskr.models import Task
from taskr.storage import Storage


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------


def test_task_defaults():
    t = Task(title="Buy milk")
    assert t.title == "Buy milk"
    assert t.done is False
    assert len(t.id) == 8
    assert t.priority == "medium"


def test_task_priority_explicit():
    t = Task(title="Hot", priority="high")
    assert t.priority == "high"
    assert t.priority_rank == 0


def test_task_invalid_priority():
    with pytest.raises(ValueError):
        Task(title="Bad", priority="urgent")


def test_task_roundtrip():
    t = Task(title="Write tests")
    assert Task.from_dict(t.to_dict()) == t


def test_task_roundtrip_with_priority():
    t = Task(title="Write tests", priority="high")
    assert Task.from_dict(t.to_dict()) == t


def test_task_from_dict_default_priority_missing():
    t = Task.from_dict(
        {
            "id": "abc12345",
            "title": "Legacy",
            "done": False,
            "created_at": "2024-01-01T00:00:00",
        }
    )
    assert t.priority == "medium"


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


def test_storage_persists_priority(storage: Storage):
    storage.add(Task(title="High", priority="high"))
    loaded = storage.load()
    assert loaded[0].priority == "high"


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------


def _parse(args):
    from taskr.cli import build_parser

    return build_parser().parse_args(args)


def test_add_parser_priority_default(tmp_path, monkeypatch):
    ns = _parse(["add", "Do something"])
    assert ns.priority == "medium"


def test_add_parser_priority_high(tmp_path):
    ns = _parse(["add", "Do something", "--priority", "high"])
    assert ns.priority == "high"


def test_add_parser_priority_invalid_rejected(capsys):
    from taskr.cli import build_parser

    with pytest.raises(SystemExit):
        build_parser().parse_args(["add", "Do", "--priority", "urgent"])


def test_cmd_add_persists_priority(storage: Storage):
    from taskr.cli import cmd_add

    args = argparse.Namespace(title="Fix prod", priority="high")
    cmd_add(args, storage)
    loaded = storage.load()
    assert loaded[0].priority == "high"


def test_cmd_list_sorted_by_priority(storage: Storage, capsys):
    from taskr.cli import cmd_list

    storage.add(Task(title="Low task", priority="low"))
    storage.add(Task(title="High task", priority="high"))
    storage.add(Task(title="Mid task", priority="medium"))

    cmd_list(argparse.Namespace(all=True), storage)
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    assert "[high]" in lines[0]
    assert "[medium]" in lines[1]
    assert "[low]" in lines[2]
    assert "High task" in lines[0]
    assert "Low task" in lines[2]


def test_cmd_list_displays_priority(storage: Storage, capsys):
    from taskr.cli import cmd_list

    storage.add(Task(title="Report", priority="high"))
    cmd_list(argparse.Namespace(all=True), storage)
    out = capsys.readouterr().out
    assert "[high] Report" in out


# ---------------------------------------------------------------------------
# clear command tests
# ---------------------------------------------------------------------------


def test_storage_clear_completed_returns_count(storage: Storage):
    t1 = Task(title="Done one")
    t2 = Task(title="Done two")
    t3 = Task(title="Todo one")
    for t in (t1, t2, t3):
        storage.add(t)
    storage.mark_done(t1.id)
    storage.mark_done(t2.id)

    removed = storage.clear_completed()
    assert removed == 2

    remaining = storage.load()
    assert len(remaining) == 1
    assert remaining[0].id == t3.id
    assert remaining[0].done is False


def test_storage_clear_completed_none(storage: Storage):
    storage.add(Task(title="Todo"))
    assert storage.clear_completed() == 0
    assert len(storage.load()) == 1


def test_cmd_clear_removes_only_completed(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    done_task = Task(title="Done task")
    todo_task = Task(title="Todo task")
    other_done = Task(title="Other done")
    storage.add(done_task)
    storage.add(todo_task)
    storage.add(other_done)
    storage.mark_done(done_task.id)
    storage.mark_done(other_done.id)

    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert "Cleared 2 completed tasks." in out

    remaining = storage.load()
    titles = {t.title for t in remaining}
    assert titles == {"Todo task"}
    assert all(not t.done for t in remaining)


def test_cmd_clear_no_completed(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    storage.add(Task(title="Todo one"))
    storage.add(Task(title="Todo two"))

    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert out.strip() == "No completed tasks to clear."
    assert len(storage.load()) == 2


def test_cmd_clear_singular_message(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    done_task = Task(title="Only done")
    todo_task = Task(title="Keep me")
    storage.add(done_task)
    storage.add(todo_task)
    storage.mark_done(done_task.id)

    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert "Cleared 1 completed task." in out


def test_clear_subparser_registered():
    from taskr.cli import build_parser

    ns = build_parser().parse_args(["clear"])
    assert ns.command == "clear"
