"""Taskr CLI — a minimal command-line task manager."""

from __future__ import annotations

import argparse
import sys

from taskr.models import PRIORITIES, DEFAULT_PRIORITY, Task
from taskr.storage import Storage


def cmd_add(args: argparse.Namespace, storage: Storage) -> None:
    task = Task(title=args.title, priority=args.priority)
    storage.add(task)
    print(f"Added task [{task.id}]: {task.title}")


def cmd_list(args: argparse.Namespace, storage: Storage) -> None:
    tasks = storage.load()
    if not tasks:
        print("No tasks yet. Use `taskr add` to create one.")
        return

    if not args.all:
        tasks = [t for t in tasks if not t.done]

    if not tasks:
        print("All tasks are done! 🎉")
        return

    tasks = sorted(tasks, key=lambda t: t.priority_rank)

    for task in tasks:
        status = "✓" if task.done else "○"
        print(f"  [{task.id}] {status} [{task.priority}] {task.title}")


def cmd_done(args: argparse.Namespace, storage: Storage) -> None:
    if storage.mark_done(args.id):
        print(f"Marked task {args.id} as done.")
    else:
        print(f"No task found with id {args.id!r}.", file=sys.stderr)
        sys.exit(1)


def cmd_remove(args: argparse.Namespace, storage: Storage) -> None:
    if storage.remove(args.id):
        print(f"Removed task {args.id}.")
    else:
        print(f"No task found with id {args.id!r}.", file=sys.stderr)
        sys.exit(1)


def cmd_edit(args: argparse.Namespace, storage: Storage) -> None:
    try:
        storage.edit_task(args.id, args.title)
    except KeyError:
        print(f"No task found with id {args.id!r}.", file=sys.stderr)
        sys.exit(1)
    print(f"Updated task {args.id}: {args.title}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskr",
        description="A minimal command-line task manager.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # add
    add_p = subparsers.add_parser("add", help="Add a new task.")
    add_p.add_argument("title", help="Task title.")
    add_p.add_argument(
        "--priority",
        choices=PRIORITIES,
        default=DEFAULT_PRIORITY,
        help="Task priority (high, medium, low). Defaults to medium.",
    )

    # list
    list_p = subparsers.add_parser("list", help="List tasks.")
    list_p.add_argument(
        "--all", action="store_true", help="Include completed tasks."
    )

    # done
    done_p = subparsers.add_parser("done", help="Mark a task as done.")
    done_p.add_argument("id", help="Task ID.")

    # remove
    remove_p = subparsers.add_parser("remove", help="Remove a task.")
    remove_p.add_argument("id", help="Task ID.")

    # edit
    edit_p = subparsers.add_parser("edit", help="Edit a task's title.")
    edit_p.add_argument("id", help="Task ID.")
    edit_p.add_argument("title", help="New task title.")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    storage = Storage()

    dispatch = {
        "add": cmd_add,
        "list": cmd_list,
        "done": cmd_done,
        "remove": cmd_remove,
        "edit": cmd_edit,
    }
    dispatch[args.command](args, storage)


if __name__ == "__main__":
    main()
