#!/usr/bin/env python3
"""One-command pipeline for repo-speed-guide:
1. Validate JSON contract + real repo file paths + secret hygiene
2. Render deterministic 100% offline single-file HTML
3. Audit HTML (zero external http(s) asset URLs)
4. Optionally run headless Chrome screenshot verification (--check-chrome)
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from render_guide import render_html
from validate_guide import validate_data

EXTERNAL_ASSET_RE = re.compile(r"""(?:src|href)\s*=\s*["']https?://""", re.IGNORECASE)


def find_chrome() -> str | None:
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def run_chrome_check(html_path: Path, screenshot_dir: Path | None) -> tuple[bool, list[Path], str]:
    chrome = find_chrome()
    if not chrome:
        return True, [], "Chrome/Chromium not found; skipped headless screenshot check."

    out_dir = screenshot_dir or Path(tempfile.mkdtemp(prefix="repo-speed-guide-shot-"))
    out_dir.mkdir(parents=True, exist_ok=True)
    top_png = out_dir / f"{html_path.stem}_top.png"
    full_png = out_dir / f"{html_path.stem}_full.png"
    url = html_path.resolve().as_uri()

    for png, size in ((top_png, "1440,1100"), (full_png, "1440,4800")):
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--window-size={size}",
            "--virtual-time-budget=2200",
            f"--screenshot={png}",
            url,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if proc.returncode != 0 or not png.exists() or png.stat().st_size == 0:
            return False, [], f"Chrome screenshot failed ({proc.returncode}): {proc.stderr[-300:]}"

    return True, [top_png, full_png], f"Chrome rendered cleanly -> {out_dir}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate, render, and verify a repo-speed-guide HTML.")
    parser.add_argument("--input", "-i", required=True, type=Path, help="Input guide JSON path")
    parser.add_argument("--out", "-o", required=True, type=Path, help="Output single-file HTML path")
    parser.add_argument("--repo", "-r", type=Path, default=None, help="Target repo root for 100% real path verification")
    parser.add_argument("--strict-warnings", action="store_true", help="Treat validation warnings as errors")
    parser.add_argument("--check-chrome", action="store_true", help="Render screenshots in headless Chrome")
    parser.add_argument("--screenshot-dir", type=Path, default=None, help="Directory to store Chrome screenshots")
    args = parser.parse_args()

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: Cannot parse JSON {args.input}: {exc}", file=sys.stderr)
        return 1

    errors, warnings, stats = validate_data(data, args.repo)
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    if errors or (args.strict_warnings and warnings):
        print(f"BUILD BLOCKED: {len(errors)} error(s), {len(warnings)} warning(s).", file=sys.stderr)
        return 1

    output_html = render_html(data)
    ext_hits = EXTERNAL_ASSET_RE.findall(output_html)
    if ext_hits:
        print(f"ERROR: Offline HTML violation — external asset references found: {ext_hits}", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output_html, encoding="utf-8")

    print(
        f"BUILT: {args.out} ({len(output_html.encode('utf-8')):,} bytes | mode={data['meta']['mode']} | "
        f"{stats['flows']} flows, {stats['nodes']} nodes, {stats['paths_checked']} repo paths verified, 0 external assets)"
    )

    if args.check_chrome:
        ok, shots, msg = run_chrome_check(args.out, args.screenshot_dir)
        print(msg)
        if not ok:
            return 1
        for s in shots:
            print(f"  SHOT: {s}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
