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

# Add a task with a priority (high / medium / low; defaults to medium)
taskr add "Fix prod bug" --priority high

# List pending tasks
taskr list

# List all tasks (including completed)
taskr list --all

# Mark a task as done
taskr done <task-id>

# Remove a task
taskr remove <task-id>
```

## Running tests

```bash
pip install pytest
pytest
```

## Contributing

Issues and PRs welcome!
