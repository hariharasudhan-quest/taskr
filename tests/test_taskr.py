"""Tests for taskr."""

from __future__ import annotations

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


def test_task_roundtrip():
    t = Task(title="Write tests")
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
# Due date tests
# ---------------------------------------------------------------------------


def test_task_due_date_default_none():
    t = Task(title="No due date")
    assert t.due_date is None


def test_task_with_due_date_roundtrip():
    t = Task(title="File taxes", due_date="2024-04-15")
    assert Task.from_dict(t.to_dict()) == t


def test_task_without_due_date_roundtrip():
    t = Task(title="No due date")
    assert Task.from_dict(t.to_dict()) == t
    assert Task.from_dict(t.to_dict()).due_date is None


def test_storage_preserves_due_date(storage: Storage):
    task = Task(title="File taxes", due_date="2024-04-15")
    storage.add(task)
    loaded = storage.load()
    assert loaded[0].due_date == "2024-04-15"


def test_storage_preserves_missing_due_date(storage: Storage):
    task = Task(title="No due date")
    storage.add(task)
    loaded = storage.load()
    assert loaded[0].due_date is None


def test_add_with_due_arg(storage: Storage):
    from taskr.cli import build_parser, cmd_add

    parser = build_parser()
    args = parser.parse_args(["add", "File taxes", "--due", "2024-04-15"])
    cmd_add(args, storage)
    tasks = storage.load()
    assert len(tasks) == 1
    assert tasks[0].title == "File taxes"
    assert tasks[0].due_date == "2024-04-15"


def test_add_without_due_arg_defaults_none(storage: Storage):
    from taskr.cli import build_parser, cmd_add

    parser = build_parser()
    args = parser.parse_args(["add", "No due"])
    cmd_add(args, storage)
    tasks = storage.load()
    assert tasks[0].due_date is None


def test_list_with_due_date_renders_inline(storage: Storage, capsys):
    from taskr.cli import build_parser, cmd_list

    storage.add(Task(title="File taxes", due_date="2024-04-15"))
    parser = build_parser()
    args = parser.parse_args(["list"])
    cmd_list(args, storage)
    out = capsys.readouterr().out
    assert "(Due: 2024-04-15)" in out


def test_list_without_due_date_omits_marker(storage: Storage, capsys):
    from taskr.cli import build_parser, cmd_list

    storage.add(Task(title="Plain task"))
    parser = build_parser()
    args = parser.parse_args(["list"])
    cmd_list(args, storage)
    out = capsys.readouterr().out
    assert "Due:" not in out
