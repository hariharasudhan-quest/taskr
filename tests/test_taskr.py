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


def test_stats_parser_registered():
    ns = _parse(["stats"])
    assert ns.command == "stats"


def test_cmd_stats_empty(storage: Storage, capsys):
    from taskr.cli import cmd_stats

    cmd_stats(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert out.strip() == "Total: 0 | Pending: 0 | Done: 0"


def test_cmd_stats_counts(storage: Storage, capsys):
    from taskr.cli import cmd_stats

    t1 = Task(title="One")
    t2 = Task(title="Two", done=True)
    t3 = Task(title="Three")
    storage.add(t1)
    storage.add(t2)
    storage.add(t3)

    cmd_stats(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert out.strip() == "Total: 3 | Pending: 2 | Done: 1"


def test_cmd_stats_all_done(storage: Storage, capsys):
    from taskr.cli import cmd_stats

    storage.add(Task(title="Done one", done=True))
    storage.add(Task(title="Done two", done=True))

    cmd_stats(argparse.Namespace(), storage)
    out = capsys.readouterr().out
    assert out.strip() == "Total: 2 | Pending: 0 | Done: 2"
