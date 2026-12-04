"""Playwright Chromium rendering session shared across B1/B2/B3/B4/B8."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Optional

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from enfoldai.design.media import atomic_write_bytes


def _launch_chromium(pw: Playwright) -> Browser:
    """Launch bundled Playwright Chromium, falling back to system Chrome/Edge if needed."""
    args = [
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--font-render-hinting=none",
    ]
    try:
        return pw.chromium.launch(headless=True, args=args)
    except Exception:
        for channel in ("chrome", "msedge"):
            try:
                return pw.chromium.launch(headless=True, channel=channel, args=args)
            except Exception:
                continue
        raise


class ChromiumRenderer:
    """Reusable Playwright Chromium context for fast batch HTML -> PNG / PDF / DOM QA."""

    def __init__(self) -> None:
        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._page: Optional[Page] = None
        self._page_size: Optional[tuple[int, int]] = None

    def __enter__(self) -> "ChromiumRenderer":
        self._pw = sync_playwright().start()
        self._browser = _launch_chromium(self._pw)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._page is not None:
            self._page.close()
            self._page = None
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._pw is not None:
            self._pw.stop()
            self._pw = None

    def _get_page(self, width: int, height: int) -> Page:
        if self._browser is None:
            raise RuntimeError("ChromiumRenderer must be used inside a `with` block.")
        if self._page is None:
            self._page = self._browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
            )
            self._page_size = (width, height)
        elif self._page_size != (width, height):
            self._page.set_viewport_size({"width": width, "height": height})
            self._page_size = (width, height)
        return self._page

    def _with_page(
        self,
        html: str,
        *,
        width: int,
        height: int,
        callback: Callable[[Page], Any],
        device_scale_factor: int = 1,
    ) -> Any:
        _ = device_scale_factor
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".html",
            encoding="utf-8",
            delete=False,
        ) as tmp:
            tmp.write(html)
            html_path = Path(tmp.name)
        try:
            page = self._get_page(width, height)
            page.goto(html_path.as_uri(), wait_until="load")
            page.evaluate("() => document.fonts.ready")
            return callback(page)
        finally:
            try:
                os.unlink(html_path)
            except OSError:
                pass

    def render_png(
        self,
        html: str,
        out_path: Path,
        *,
        width: int,
        height: int,
        full_page: bool = False,
        inspect: Optional[Callable[[Page], Any]] = None,
    ) -> Any:
        """Render HTML to PNG at exact viewport dimensions, optionally running DOM QA."""
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        def _capture(page: Page) -> Any:
            page.screenshot(path=str(target), full_page=full_page, type="png")
            return inspect(page) if inspect is not None else None

        return self._with_page(html, width=width, height=height, callback=_capture)

    def render_pdf(
        self,
        html: str,
        out_path: Path,
        *,
        width_px: int,
        height_px: int,
        a4: bool = False,
    ) -> Path:
        """Render HTML to vector PDF using Chromium's print layout engine."""
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        def _print(page: Page) -> None:
            if a4:
                pdf_bytes = page.pdf(
                    format="A4",
                    print_background=True,
                    margin={"top": "0mm", "right": "0mm", "bottom": "0mm", "left": "0mm"},
                )
            else:
                pdf_bytes = page.pdf(
                    width=f"{width_px}px",
                    height=f"{height_px}px",
                    print_background=True,
                    margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
                )
            atomic_write_bytes(target, pdf_bytes)

        self._with_page(html, width=width_px, height=height_px, callback=_print)
        return target

    def inspect_dom(
        self,
        html: str,
        *,
        width: int,
        height: int,
        inspector: Callable[[Page], Any],
    ) -> Any:
        """Load HTML in Chromium and execute a DOM inspection callback."""
        return self._with_page(html, width=width, height=height, callback=inspector)
