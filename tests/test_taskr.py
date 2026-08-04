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


def test_clear_completed_only_removes_done(storage: Storage):
    from taskr.cli import cmd_clear

    done1 = Task(title="Done one")
    done2 = Task(title="Done two")
    pending = Task(title="Pending")
    for t in (done1, done2, pending):
        storage.add(t)
    storage.mark_done(done1.id)
    storage.mark_done(done2.id)

    cmd_clear(argparse.Namespace(), storage)

    remaining = storage.load()
    assert len(remaining) == 1
    assert remaining[0].title == "Pending"
    assert remaining[0].done is False


def test_clear_completed_message_count(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    d1 = Task(title="Done one")
    d2 = Task(title="Done two")
    d3 = Task(title="Done three")
    p = Task(title="Pending")
    for t in (d1, d2, d3, p):
        storage.add(t)
    for tid in (d1.id, d2.id, d3.id):
        storage.mark_done(tid)

    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert "Cleared 3 completed tasks." in out


def test_clear_completed_none_message(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    storage.add(Task(title="Pending"))
    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert "No completed tasks to clear." in out
    assert len(storage.load()) == 1


def test_clear_completed_single_task_pluralization(storage: Storage, capsys):
    from taskr.cli import cmd_clear

    d = Task(title="Done one")
    p = Task(title="Pending")
    storage.add(d)
    storage.add(p)
    storage.mark_done(d.id)

    cmd_clear(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert "Cleared 1 completed task." in out


def test_storage_clear_completed_returns_count(storage: Storage):
    d1 = Task(title="Done one")
    d2 = Task(title="Done two")
    p = Task(title="Pending")
    for t in (d1, d2, p):
        storage.add(t)
    storage.mark_done(d2.id)
    storage.mark_done(d1.id)

    assert storage.clear_completed() == 2
    assert [t.title for t in storage.load()] == ["Pending"]


def test_storage_clear_completed_empty(storage: Storage):
    assert storage.clear_completed() == 0
    assert storage.load() == []
