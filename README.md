# taskr

A minimal command-line task manager written in Python.

## Installation

```bash
pip install -e .
```

## Usage

```bash
# Add a task
taskr add "Write the quarterly report"

# List pending tasks
taskr list

# List all tasks (including completed)
taskr list --all

# Mark a task as done
taskr done <task-id>

# Remove a task
taskr remove <task-id>

# Remove all completed tasks
taskr clear
```

## Running tests

```bash
pip install pytest
pytest
```

## Contributing

Issues and PRs welcome!
