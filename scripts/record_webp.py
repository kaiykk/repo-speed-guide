#!/usr/bin/env python3
"""Optional helper: record an animated WebP preview of the Live Architecture Panel.

Requires: playwright + Pillow (not needed for build_guide.py).
Captures smooth glowing packet motion across all steps of the first flow.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright


def record_live_panel(
    html_path: Path,
    out_webp: Path,
    theme: str | None = None,
    width: int = 860,
    steps_to_capture: int = 6,
    frames_per_step: int = 5,
    frame_ms: int = 160,
) -> None:
    url = html_path.resolve().as_uri()
    frames: list[Image.Image] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True, channel="chrome")
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1220, "height": 900}, device_scale_factor=1.5)
        page.goto(url, wait_until="networkidle")

        if theme in ("light", "dark"):
            page.evaluate(f'document.documentElement.setAttribute("data-theme", "{theme}")')

        # Pause auto-timer so we step cleanly and deterministically across every node
        page.locator("#btn-play").click()
        # Hide top sticky nav & hero so element screenshot of #live-panel is crisp
        page.evaluate(
            """() => {
            const nav = document.querySelector('.topnav');
            if (nav) nav.style.display = 'none';
            const panel = document.querySelector('#live-panel');
            if (panel) panel.scrollIntoView({ behavior: 'instant', block: 'start' });
        }"""
        )
        page.wait_for_timeout(120)

        panel = page.locator("#live-panel")

        for step_i in range(steps_to_capture):
            if step_i > 0:
                page.locator("#btn-next-step").click()
                page.wait_for_timeout(60)

            for f_i in range(frames_per_step):
                phase = 0.10 + (0.80 * f_i / max(1, frames_per_step - 1))
                # Drive packet dot & trail cleanly along the active edge
                page.evaluate(
                    """(ph) => {
                    const svg = document.getElementById('live-svg');
                    const dot = svg && svg.querySelector('#packet-dot');
                    const trail = svg && svg.querySelector('#packet-trail');
                    const activePaths = Array.from(svg ? svg.querySelectorAll('path[id^="edge-"]') : [])
                      .filter(el => el.getAttribute('stroke') === 'var(--acc1)');
                    const pathEl = activePaths[0];
                    if (pathEl && dot && trail) {
                      const len = pathEl.getTotalLength();
                      const p1 = pathEl.getPointAtLength(len * ph);
                      const p0 = pathEl.getPointAtLength(len * Math.max(0, ph - 0.10));
                      dot.setAttribute('cx', p1.x.toFixed(1));
                      dot.setAttribute('cy', p1.y.toFixed(1));
                      trail.setAttribute('cx', p0.x.toFixed(1));
                      trail.setAttribute('cy', p0.y.toFixed(1));
                    }
                    if (svg) {
                      svg.querySelectorAll('.ambient-dot').forEach((ad, idx) => {
                        const eid = ad.getAttribute('data-edge');
                        const ep = svg.querySelector('#edge-' + CSS.escape(eid));
                        if (!ep || ep === pathEl) return;
                        const len = ep.getTotalLength();
                        const pt = ep.getPointAtLength(len * ((ph * 0.7 + idx * 0.21) % 1));
                        ad.setAttribute('cx', pt.x.toFixed(1));
                        ad.setAttribute('cy', pt.y.toFixed(1));
                      });
                    }
                }""",
                    phase,
                )
                raw = panel.screenshot(type="png")
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                if img.width != width:
                    new_h = round(img.height * (width / img.width))
                    img = img.resize((width, new_h), Image.Resampling.LANCZOS)
                frames.append(img)

        browser.close()

    # Normalize all frames to identical (width, max_height) so animated WebP never shifts or errors
    bg_rgb = (11, 16, 27) if theme == "dark" else (246, 247, 251)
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
        quality=82,
        method=4,
    )
    print(f"RECORDED: {out_webp} ({len(normalized)} frames, {w_even}x{max_h}, {out_webp.stat().st_size:,} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Record animated WebP of a guide's Live Architecture Panel.")
    parser.add_argument("--html", required=True, type=Path, help="Input rendered HTML guide")
    parser.add_argument("--out", required=True, type=Path, help="Output animated WebP path")
    parser.add_argument("--theme", choices=["light", "dark"], default=None, help="Force theme override")
    parser.add_argument("--width", type=int, default=860, help="Output width in px (default 860)")
    args = parser.parse_args()

    record_live_panel(args.html, args.out, theme=args.theme, width=args.width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
