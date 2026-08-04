"""Task data model."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime


PRIORITIES = ("high", "medium", "low")
DEFAULT_PRIORITY = "medium"


@dataclass
class Task:
    """Represents a single task."""

    title: str
    done: bool = False
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    priority: str = DEFAULT_PRIORITY

    def __post_init__(self) -> None:
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("task title must be a non-empty string")
        self.title = self.title.strip()
        if self.priority not in PRIORITIES:
            raise ValueError(
                f"invalid priority {self.priority!r}; must be one of {PRIORITIES}"
            )

    @property
    def priority_rank(self) -> int:
        """Lower rank sorts first (high -> 0, medium -> 1, low -> 2)."""
        return PRIORITIES.index(self.priority)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "done": self.done,
            "created_at": self.created_at,
            "priority": self.priority,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        return cls(
            id=data["id"],
            title=data["title"],
            done=data.get("done", False),
            created_at=data.get("created_at", datetime.utcnow().isoformat()),
            priority=data.get("priority", DEFAULT_PRIORITY),
        )
