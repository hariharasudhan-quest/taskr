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


def test_edit_task(storage: Storage):
    task = Task(title="Old title")
    storage.add(task)
    storage.edit_task(task.id, "New title")
    loaded = storage.load()
    assert len(loaded) == 1
    assert loaded[0].id == task.id
    assert loaded[0].title == "New title"


def test_edit_task_missing_raises(storage: Storage):
    with pytest.raises(KeyError):
        storage.edit_task("notexist", "New title")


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


def test_edit_parser_accepts_id_and_title():
    ns = _parse(["edit", "abc12345", "Updated title here"])
    assert ns.id == "abc12345"
    assert ns.title == "Updated title here"


def test_cmd_edit_updates_title(storage: Storage, capsys):
    from taskr.cli import cmd_edit, cmd_list

    storage.add(Task(title="Original"))
    task = storage.load()[0]
    cmd_edit(argparse.Namespace(id=task.id, title="Edited title"), storage)
    out = capsys.readouterr().out
    assert "Edited title" in out
    assert storage.load()[0].title == "Edited title"

    cmd_list(argparse.Namespace(all=True), storage)
    list_out = capsys.readouterr().out
    assert "Edited title" in list_out
    assert "Original" not in list_out


def test_cmd_edit_missing_id_exits(storage: Storage, capsys):
    from taskr.cli import cmd_edit

    with pytest.raises(SystemExit):
        cmd_edit(argparse.Namespace(id="notexist", title="Whatever"), storage)
    err = capsys.readouterr().err
    assert "notexist" in err
