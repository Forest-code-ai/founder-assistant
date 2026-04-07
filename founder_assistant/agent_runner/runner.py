"""Run one queued task with strict policy and bounded tools."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

from founder_assistant.service import FounderAssistant
from founder_assistant.utils import now_iso

from .dispatcher import ToolDispatcher
from .planner import OllamaPlanner
from .policy import PolicyViolation, validate_plan
from .queue import append_run_log, ensure_queue, load_task, move_task, next_pending_task, write_task
from .safe_exec import SafeCommandExecutor


def run_one_cycle(
    queue_root: str | Path = "runtime_memory/task_queue",
    memory_root: str | Path = "runtime_memory",
    repo_root: str | Path = ".",
    ollama_model: str = "llama3.1",
    ollama_host: str = "http://127.0.0.1:11434",
) -> dict[str, Any]:
    queue = ensure_queue(queue_root)
    global_log = queue.logs / "runner_cycles.jsonl"

    pending = next_pending_task(queue)
    if pending is None:
        summary = {"status": "idle", "message": "no pending tasks"}
        append_run_log(global_log, summary)
        return summary

    running_task_path = move_task(pending, queue.running)
    run_id = f"{running_task_path.stem}-{now_iso().replace(':', '').replace('-', '')}"
    run_artifacts = queue.artifacts / run_id
    run_artifacts.mkdir(parents=True, exist_ok=True)
    run_log = queue.logs / f"{run_id}.jsonl"

    append_run_log(run_log, {"event": "run_started", "task_file": running_task_path.name, "run_id": run_id})
    task = load_task(running_task_path)

    try:
        memory_context = _build_memory_context(memory_root)
        planner = OllamaPlanner(model=ollama_model, host=ollama_host)
        plan = planner.plan_task(task=task, memory_context=memory_context)
        approved_external = set(task.get("approved_external_actions", []))
        validate_plan(plan, approved_external_actions=approved_external)
        append_run_log(run_log, {"event": "plan_validated", "plan": plan})

        dispatcher = ToolDispatcher(
            safe_exec=SafeCommandExecutor(memory_root=memory_root, repo_root=repo_root),
        )
        results: list[dict[str, Any]] = []
        for action in plan["actions"]:
            result = dispatcher.dispatch(action, run_artifacts_dir=run_artifacts)
            results.append({"action_id": action["id"], "tool": action["tool"], "result": result})
            append_run_log(run_log, {"event": "action_executed", "action_id": action["id"], "result": result})

        task["run"] = {
            "status": "done",
            "run_id": run_id,
            "finished_at": now_iso(),
            "plan": plan,
            "results": results,
            "artifacts_dir": str(run_artifacts),
            "log_file": str(run_log),
        }
        write_task(running_task_path, task)
        done_path = move_task(running_task_path, queue.done)
        summary = {"status": "done", "task_file": done_path.name, "run_id": run_id}
        append_run_log(global_log, summary)
        return summary

    except Exception as exc:
        task["run"] = {
            "status": "failed",
            "run_id": run_id,
            "failed_at": now_iso(),
            "error": str(exc),
            "artifacts_dir": str(run_artifacts),
            "log_file": str(run_log),
        }
        write_task(running_task_path, task)
        failed_path = move_task(running_task_path, queue.failed)
        append_run_log(run_log, {"event": "run_failed", "error": str(exc)})
        summary = {"status": "failed", "task_file": failed_path.name, "run_id": run_id, "error": str(exc)}
        append_run_log(global_log, summary)
        return summary


def _build_memory_context(memory_root: str | Path) -> dict[str, Any]:
    app = FounderAssistant(memory_root=memory_root)
    commitments = app.query.open_commitments()
    initiatives = app.query.active_initiatives()
    unresolved = app.query.unresolved_decisions()
    people = app.query.recent_people(days=14)
    artifacts = app.query.recent_artifacts(days=14)

    return {
        "counts": {
            "open_commitments": len(commitments),
            "active_initiatives": len(initiatives),
            "unresolved_decisions": len(unresolved),
            "recent_people": len(people),
            "recent_artifacts": len(artifacts),
        },
        "top_commitments": [r["metadata"].get("title", "Untitled") for r in commitments[:5]],
        "top_initiatives": [r["metadata"].get("title", "Untitled") for r in initiatives[:5]],
        "top_unresolved_decisions": [r["metadata"].get("title", "Untitled") for r in unresolved[:5]],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run one safe local agent cycle.")
    parser.add_argument("--queue-root", default="runtime_memory/task_queue")
    parser.add_argument("--memory-root", default="runtime_memory")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--ollama-model", default="llama3.1")
    parser.add_argument("--ollama-host", default="http://127.0.0.1:11434")
    parser.add_argument("--json", action="store_true", help="Print machine-readable summary.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_one_cycle(
        queue_root=args.queue_root,
        memory_root=args.memory_root,
        repo_root=args.repo_root,
        ollama_model=args.ollama_model,
        ollama_host=args.ollama_host,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=True))
    else:
        if result["status"] == "idle":
            print("agent-runner: idle (no pending tasks)")
        elif result["status"] == "done":
            print(f"agent-runner: done {result['task_file']} run_id={result['run_id']}")
        else:
            print(f"agent-runner: failed {result['task_file']} run_id={result['run_id']} error={result['error']}")
    return 0 if result["status"] in {"idle", "done"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
