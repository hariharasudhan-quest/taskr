"""Tests for taskr."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from taskr.models import Task
from taskr.storage import Storage
from taskr.cli import build_parser, cmd_add, cmd_list


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------


def test_task_defaults():
    t = Task(title="Buy milk")
    assert t.title == "Buy milk"
    assert t.done is False
    assert len(t.id) == 8


def test_task_roundtrip():
    t = Task(title="Write tests")
    assert Task.from_dict(t.to_dict()) == t


def test_task_due_date_default_none():
    t = Task(title="No deadline")
    assert t.due_date is None


def test_task_due_date_roundtrip():
    t = Task(title="File taxes", due_date="2024-04-15")
    assert t.due_date == "2024-04-15"
    assert Task.from_dict(t.to_dict()) == t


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


# ---------------------------------------------------------------------------
# CLI add --due / list display tests
# ---------------------------------------------------------------------------


def _run(args, storage):
    parser = build_parser()
    parsed = parser.parse_args(args)
    {
        "add": cmd_add,
        "list": cmd_list,
        "done": None,
        "remove": None,
    }[parsed.command](parsed, storage)
    return parsed


def test_cmd_add_with_due(storage: Storage, capsys):
    _run(["add", "File taxes", "--due", "2024-04-15"], storage)
    tasks = storage.load()
    assert len(tasks) == 1
    assert tasks[0].title == "File taxes"
    assert tasks[0].due_date == "2024-04-15"


def test_cmd_add_without_due(storage: Storage, capsys):
    _run(["add", "Walk dog"], storage)
    tasks = storage.load()
    assert tasks[0].due_date is None


def test_cmd_list_displays_due(storage: Storage, capsys):
    _run(["add", "File taxes", "--due", "2024-04-15"], storage)
    capsys.readouterr()
    _run(["list"], storage)
    out = capsys.readouterr().out
    assert "(Due: 2024-04-15)" in out
    assert "File taxes" in out


def test_cmd_list_no_due_when_absent(storage: Storage, capsys):
    _run(["add", "Walk dog"], storage)
    capsys.readouterr()
    _run(["list"], storage)
    out = capsys.readouterr().out
    assert "Due:" not in out
    assert "Walk dog" in out
