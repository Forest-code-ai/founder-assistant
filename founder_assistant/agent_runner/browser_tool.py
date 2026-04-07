"""Playwright browser jobs with isolated context and artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse


class BrowserToolError(RuntimeError):
    """Raised when browser job fails."""


class BrowserTool:
    def __init__(self, artifacts_dir: str | Path) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def run_open_public_url(self, url: str, timeout_ms: int = 20000) -> dict[str, Any]:
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise BrowserToolError(f"Invalid URL for browser job: {url}")

        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            raise BrowserToolError(
                "Playwright is not installed. Install with: pip install playwright && playwright install chromium"
            ) from exc

        screenshot_path = self.artifacts_dir / "page.png"
        summary_path = self.artifacts_dir / "page_summary.txt"

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            # Isolated non-persistent context; does not touch personal browser profile.
            context = browser.new_context()
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            title = page.title().strip()
            body_text = page.inner_text("body").strip()
            summary = _summarize_text(body_text)
            page.screenshot(path=str(screenshot_path), full_page=True)
            context.close()
            browser.close()

        summary_path.write_text(f"URL: {url}\nTitle: {title}\n\nSummary:\n{summary}\n", encoding="utf-8")
        return {
            "ok": True,
            "url": url,
            "title": title,
            "screenshot_path": str(screenshot_path),
            "summary_path": str(summary_path),
        }


def _summarize_text(text: str, max_chars: int = 1200) -> str:
    if not text:
        return "(empty page text)"
    cleaned = " ".join(text.split())
    return cleaned[:max_chars]
