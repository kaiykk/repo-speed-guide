#!/usr/bin/env python3
"""Optional helper: record an animated WebP preview of the Live Architecture Panel.

Requires: playwright + Pillow (not needed for build_guide.py).
Uses window.__setFrame(stepIdx, phase) so the recorded WebP shows crisp live motion
with active running status (never 'Paused' / 'Resume').
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright


def record_live_panel(
    html_path: Path,
    out_webp: Path,
    theme: str = "light",
    width: int = 920,
    steps_to_capture: int = 6,
    frames_per_step: int = 5,
    frame_ms: int = 165,
) -> None:
    url = html_path.resolve().as_uri()
    frames: list[Image.Image] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True, channel="chrome")
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 960}, device_scale_factor=1.5)
        page.goto(url, wait_until="networkidle")

        page.evaluate(f'document.documentElement.setAttribute("data-theme", "{theme}")')
        # Hide top sticky nav & add subtle outer breathing padding around #live-panel for clean framing
        page.evaluate(
            """() => {
            const nav = document.querySelector('.topnav');
            if (nav) nav.style.display = 'none';
            const panel = document.querySelector('#live-panel');
            if (panel) {
              panel.style.marginTop = '0';
              panel.style.borderTop = 'none';
              panel.style.padding = '20px 22px 22px';
              panel.style.background = getComputedStyle(document.body).backgroundColor;
              panel.scrollIntoView({ behavior: 'instant', block: 'start' });
            }
        }"""
        )
        page.wait_for_timeout(120)

        panel = page.locator("#live-panel")

        for step_i in range(steps_to_capture):
            for f_i in range(frames_per_step):
                phase = 0.12 + (0.76 * f_i / max(1, frames_per_step - 1))
                page.evaluate("([s, ph]) => window.__setFrame(s, ph)", [step_i, phase])
                page.wait_for_timeout(20)
                raw = panel.screenshot(type="png")
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                if img.width != width:
                    new_h = round(img.height * (width / img.width))
                    img = img.resize((width, new_h), Image.Resampling.LANCZOS)
                frames.append(img)

        browser.close()

    # Normalize all frames to identical even dimensions with warm paper background
    bg_rgb = (22, 21, 19) if theme == "dark" else (250, 249, 245)
    max_h = max(f.height for f in frames)
    if max_h % 2 == 1:
        max_h += 1
    w_even = width if width % 2 == 0 else width + 1
    normalized: list[Image.Image] = []
    for f in frames:
        if f.size == (w_even, max_h):
            normalized.append(f)
        else:
            canvas = Image.new("RGB", (w_even, max_h), bg_rgb)
            canvas.paste(f, (0, 0))
            normalized.append(canvas)

    out_webp.parent.mkdir(parents=True, exist_ok=True)
    normalized[0].save(
        out_webp,
        format="WEBP",
        save_all=True,
        append_images=normalized[1:],
        duration=frame_ms,
        loop=0,
        quality=84,
        method=4,
    )
    print(f"RECORDED: {out_webp} ({len(normalized)} frames, {w_even}x{max_h}, {out_webp.stat().st_size:,} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Record animated WebP of a guide's Live Architecture Panel.")
    parser.add_argument("--html", required=True, type=Path, help="Input rendered HTML guide")
    parser.add_argument("--out", required=True, type=Path, help="Output animated WebP path")
    parser.add_argument("--theme", choices=["light", "dark"], default="light", help="Theme (default: light)")
    parser.add_argument("--width", type=int, default=920, help="Output width in px (default 920)")
    args = parser.parse_args()

    record_live_panel(args.html, args.out, theme=args.theme, width=args.width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
