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


def test_cmd_list_default_order_is_by_id(storage: Storage, capsys):
    from taskr.cli import cmd_list

    low = Task(title="Low task", priority="low")
    high = Task(title="High task", priority="high")
    mid = Task(title="Mid task", priority="medium")
    storage.add(low)
    storage.add(high)
    storage.add(mid)

    cmd_list(argparse.Namespace(all=True, sort="id"), storage)
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    # Default (id) preserves storage / insertion order.
    assert "Low task" in lines[0]
    assert "High task" in lines[1]
    assert "Mid task" in lines[2]


def test_cmd_list_defaults_to_id_order_without_sort(storage: Storage, capsys):
    from taskr.cli import cmd_list

    first = Task(title="Banana")
    second = Task(title="Apple")
    storage.add(first)
    storage.add(second)

    # No --sort attribute at all (as older callers do) -> id order.
    cmd_list(argparse.Namespace(all=True), storage)
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    assert "Banana" in lines[0]
    assert "Apple" in lines[1]


def test_cmd_list_sorted_by_title(storage: Storage, capsys):
    from taskr.cli import cmd_list

    storage.add(Task(title="Cherry"))
    storage.add(Task(title="apple"))
    storage.add(Task(title="Banana"))

    cmd_list(argparse.Namespace(all=True, sort="title"), storage)
    out = capsys.readouterr().out
    lines = [line.rsplit("] ", 1)[-1] for line in out.strip().splitlines()]
    assert lines == ["apple", "Banana", "Cherry"]


def test_cmd_list_sort_parser_defaults_to_id():
    ns = _parse(["list"])
    assert ns.sort == "id"


def test_cmd_list_sort_parser_accepts_title():
    ns = _parse(["list", "--sort", "title"])
    assert ns.sort == "title"


def test_cmd_list_sort_parser_rejects_invalid(capsys):
    from taskr.cli import build_parser

    with pytest.raises(SystemExit):
        build_parser().parse_args(["list", "--sort", "priority"])


def test_cmd_list_displays_priority(storage: Storage, capsys):
    from taskr.cli import cmd_list

    storage.add(Task(title="Report", priority="high"))
    cmd_list(argparse.Namespace(all=True), storage)
    out = capsys.readouterr().out
    assert "[high] Report" in out
