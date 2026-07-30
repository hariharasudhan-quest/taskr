"""JSON file-based task storage."""

from __future__ import annotations

import json
from pathlib import Path

from taskr.models import Task

DEFAULT_PATH = Path.home() / ".taskr" / "tasks.json"


class Storage:
    """Persists tasks to a JSON file."""

    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")

    def load(self) -> list[Task]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return [Task.from_dict(d) for d in data]

    def save(self, tasks: list[Task]) -> None:
        self.path.write_text(
            json.dumps([t.to_dict() for t in tasks], indent=2),
            encoding="utf-8",
        )

    def add(self, task: Task) -> None:
        tasks = self.load()
        tasks.append(task)
        self.save(tasks)

    def remove(self, task_id: str) -> bool:
        tasks = self.load()
        before = len(tasks)
        tasks = [t for t in tasks if t.id != task_id]
        if len(tasks) == before:
            return False
        self.save(tasks)
        return True

    def mark_done(self, task_id: str) -> bool:
        tasks = self.load()
        for task in tasks:
            if task.id == task_id:
                task.done = True
                self.save(tasks)
                return True
        return False

    def edit_task(self, task_id: str, new_title: str) -> None:
        """Update a task's title in place.

        Raises KeyError if no task with the given id exists.
        """
        tasks = self.load()
        for task in tasks:
            if task.id == task_id:
                task.title = new_title
                self.save(tasks)
                return
        raise KeyError(task_id)
