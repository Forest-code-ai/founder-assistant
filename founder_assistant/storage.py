"""File-backed memory storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .constants import ENTITIES, EVENT_LOG, LOGS_DIR
from .utils import now_iso, slugify


class FileMemoryStore:
    """Persist structured records as Markdown and logs as JSONL."""

    def __init__(self, root: str | Path = "memory") -> None:
        self.root = Path(root)

    def ensure_schema(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for entity in ENTITIES:
            self.entity_dir(entity).mkdir(parents=True, exist_ok=True)
        self.logs_dir().mkdir(parents=True, exist_ok=True)
        self.event_log_path().touch(exist_ok=True)

    def logs_dir(self) -> Path:
        return self.root / LOGS_DIR

    def event_log_path(self) -> Path:
        return self.logs_dir() / EVENT_LOG

    def entity_dir(self, entity: str) -> Path:
        if entity not in ENTITIES:
            raise ValueError(f"Unknown entity: {entity}")
        return self.root / entity

    def append_event(self, event_type: str, payload: dict[str, Any]) -> None:
        self.ensure_schema()
        record = {"ts": now_iso(), "event_type": event_type, "payload": payload}
        with self.event_log_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=True) + "\n")

    def write_markdown(
        self,
        entity: str,
        title: str,
        metadata: dict[str, Any] | None = None,
        body: str = "",
        slug: str | None = None,
    ) -> Path:
        self.ensure_schema()
        metadata = dict(metadata or {})
        metadata.setdefault("title", title)
        metadata.setdefault("created_at", now_iso())
        slug_value = slugify(slug or title)
        unique_name = f"{metadata['created_at'].replace(':', '').replace('-', '')}-{slug_value}.md"
        target = self.entity_dir(entity) / unique_name
        target.write_text(self._render_markdown(metadata, body), encoding="utf-8")
        return target

    def write_or_update_markdown(
        self,
        entity: str,
        slug: str,
        title: str,
        metadata: dict[str, Any] | None = None,
        body: str = "",
    ) -> Path:
        self.ensure_schema()
        dir_path = self.entity_dir(entity)
        pattern = f"*-{slugify(slug)}.md"
        existing = sorted(dir_path.glob(pattern))
        if not existing:
            return self.write_markdown(entity, title, metadata, body=body, slug=slug)

        current_path = existing[-1]
        parsed = self.parse_markdown(current_path)
        merged_meta = parsed["metadata"]
        for key, value in (metadata or {}).items():
            if value is not None and value != "":
                merged_meta[key] = value
        merged_meta.setdefault("title", title)
        merged_body = parsed["body"].strip()
        if body.strip():
            merged_body = (merged_body + "\n\n" + body.strip()).strip()
        current_path.write_text(self._render_markdown(merged_meta, merged_body), encoding="utf-8")
        return current_path

    def list_records(self, entity: str) -> list[dict[str, Any]]:
        files = sorted(self.entity_dir(entity).glob("*.md"))
        items: list[dict[str, Any]] = []
        for path in files:
            parsed = self.parse_markdown(path)
            parsed["path"] = path
            items.append(parsed)
        return items

    def find_record_by_filename(self, entity: str, filename: str) -> dict[str, Any] | None:
        target = self.entity_dir(entity) / filename
        if not target.exists():
            return None
        parsed = self.parse_markdown(target)
        parsed["path"] = target
        return parsed

    def find_records_containing(self, entity: str, text: str) -> list[dict[str, Any]]:
        needle = text.strip().lower()
        if not needle:
            return []
        out: list[dict[str, Any]] = []
        for rec in self.list_records(entity):
            title = rec["metadata"].get("title", "").lower()
            body = rec["body"].lower()
            if needle in title or needle in body:
                out.append(rec)
        return out

    def update_markdown(
        self,
        path: str | Path,
        metadata_updates: dict[str, Any] | None = None,
        append_body: str = "",
    ) -> Path:
        record_path = Path(path)
        if not record_path.exists():
            raise FileNotFoundError(str(record_path))

        parsed = self.parse_markdown(record_path)
        metadata = parsed["metadata"]
        for key, value in (metadata_updates or {}).items():
            if value is None:
                continue
            metadata[key] = value

        body = parsed["body"].strip()
        if append_body.strip():
            body = (body + "\n\n" + append_body.strip()).strip()

        record_path.write_text(self._render_markdown(metadata, body), encoding="utf-8")
        return record_path

    def read_events(self) -> list[dict[str, Any]]:
        self.ensure_schema()
        records: list[dict[str, Any]] = []
        with self.event_log_path().open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                records.append(json.loads(line))
        return records

    @staticmethod
    def _render_markdown(metadata: dict[str, Any], body: str) -> str:
        lines = ["---"]
        for key in sorted(metadata.keys()):
            value = metadata[key]
            if isinstance(value, list):
                value_str = ", ".join(str(v) for v in value)
            else:
                value_str = str(value)
            lines.append(f"{key}: {value_str}")
        lines.append("---")
        lines.append("")
        lines.append(body.strip())
        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def parse_markdown(path: str | Path) -> dict[str, Any]:
        text = Path(path).read_text(encoding="utf-8")
        metadata: dict[str, Any] = {}
        body = text
        if text.startswith("---\n"):
            parts = text.split("\n---\n", maxsplit=1)
            if len(parts) == 2:
                raw_meta = parts[0].replace("---\n", "", 1).strip().splitlines()
                body = parts[1].strip()
                for line in raw_meta:
                    if ":" not in line:
                        continue
                    key, value = line.split(":", 1)
                    metadata[key.strip()] = value.strip()
        return {"metadata": metadata, "body": body}
