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


def test_prune_removes_only_completed(storage: Storage):
    done1 = Task(title="Done one", done=True)
    done2 = Task(title="Done two", done=True)
    pending = Task(title="Pending", done=False)
    for t in (done1, done2, pending):
        storage.add(t)

    removed = storage.prune()

    assert removed == 2
    remaining = storage.load()
    assert len(remaining) == 1
    assert remaining[0].id == pending.id
    assert remaining[0].done is False


def test_prune_preserves_all_pending(storage: Storage):
    tasks = [Task(title=f"Pending {i}") for i in range(3)]
    for t in tasks:
        storage.add(t)

    removed = storage.prune()

    assert removed == 0
    remaining = storage.load()
    assert len(remaining) == 3
    assert all(t.id in {x.id for x in tasks} for t in remaining)


def test_prune_empty_storage(storage: Storage):
    assert storage.prune() == 0
    assert storage.load() == []


def test_prune_all_done(storage: Storage):
    for i in range(2):
        storage.add(Task(title=f"Done {i}", done=True))

    assert storage.prune() == 2
    assert storage.load() == []
