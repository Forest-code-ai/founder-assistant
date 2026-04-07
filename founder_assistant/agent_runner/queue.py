"""Task queue filesystem helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from founder_assistant.utils import now_iso


@dataclass(frozen=True)
class QueuePaths:
    root: Path
    pending: Path
    running: Path
    done: Path
    failed: Path
    logs: Path
    artifacts: Path


def ensure_queue(queue_root: str | Path) -> QueuePaths:
    root = Path(queue_root)
    paths = QueuePaths(
        root=root,
        pending=root / "pending",
        running=root / "running",
        done=root / "done",
        failed=root / "failed",
        logs=root / "logs",
        artifacts=root / "artifacts",
    )
    paths.pending.mkdir(parents=True, exist_ok=True)
    paths.running.mkdir(parents=True, exist_ok=True)
    paths.done.mkdir(parents=True, exist_ok=True)
    paths.failed.mkdir(parents=True, exist_ok=True)
    paths.logs.mkdir(parents=True, exist_ok=True)
    paths.artifacts.mkdir(parents=True, exist_ok=True)
    return paths


def next_pending_task(queue_paths: QueuePaths) -> Path | None:
    candidates = sorted(queue_paths.pending.glob("*.json"))
    if not candidates:
        return None
    return candidates[0]


def load_task(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_task(path: str | Path, task: dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(task, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def move_task(path: str | Path, target_dir: str | Path) -> Path:
    src = Path(path)
    target = Path(target_dir) / src.name
    return src.replace(target)


def append_run_log(log_file: str | Path, event: dict[str, Any]) -> None:
    line = dict(event)
    line.setdefault("ts", now_iso())
    with Path(log_file).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=True) + "\n")
