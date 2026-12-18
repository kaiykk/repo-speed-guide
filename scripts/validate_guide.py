#!/usr/bin/env python3
"""Zero-dependency validator for repo-speed-guide JSON specifications.

Checks:
1. Structural & enum contract against repo-guide.schema.json expectations
2. Mode-specific adaptive_section completeness ("learning" vs "product")
3. Live panel graph integrity (node/edge references, unique IDs, label/title visual width)
4. Real repository path existence check (when --repo is provided)
5. Secret/credential hygiene check
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_TONES = {"blue", "green", "amber", "purple", "red", "neutral"}
ALLOWED_ACCENTS = {"acc1", "acc2", "acc3", "acc4", "acc5"}
ALLOWED_SLOTS = {
    "top-left",
    "top-mid",
    "top-right",
    "mid-right",
    "mid-mid",
    "mid-left",
    "bottom-wide",
}

SECRET_PATTERNS = [
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
]


def visual_width(text: str) -> float:
    """Approximate visual width in half-width units (CJK ~ 2.0, ASCII ~ 1.0)."""
    total = 0.0
    for ch in text:
        code = ord(ch)
        if code > 0x2E7F:
            total += 2.0
        elif ch.isupper():
            total += 1.15
        else:
            total += 1.0
    return total


def is_nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and len(val.strip()) > 0


def check_repo_path(repo_root: Path, rel_path: str) -> tuple[bool, str]:
    cleaned = rel_path.strip()
    if not cleaned:
        return False, "empty path"
    if cleaned.startswith("/") or cleaned.startswith("~") or re.match(r"^[A-Za-z]:[\\/]", cleaned):
        return False, f"must be repo-relative, got absolute path: {cleaned}"
    parts = Path(cleaned).parts
    if ".." in parts:
        return False, f"path traversal forbidden: {cleaned}"

    if any(ch in cleaned for ch in "*?["):
        pattern = str(repo_root / cleaned)
        matches = glob.glob(pattern, recursive=True)
        if matches:
            return True, ""
        return False, f"glob pattern matches no files in repo: {cleaned}"

    target = (repo_root / cleaned.rstrip("/")).resolve()
    root_resolved = repo_root.resolve()
    try:
        target.relative_to(root_resolved)
    except ValueError:
        return False, f"escapes repo root: {cleaned}"

    if not target.exists():
        return False, f"path does not exist in repo: {cleaned}"
    return True, ""


def collect_strings(obj: Any, prefix: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if isinstance(obj, str):
        out.append((prefix, obj))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            out.extend(collect_strings(item, f"{prefix}[{idx}]"))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{prefix}.{k}" if prefix else str(k)
            out.extend(collect_strings(v, sub))
    return out


def validate_data(
    data: Any,
    repo_root: Path | None = None,
) -> tuple[list[str], list[str], dict[str, int]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats = {"flows": 0, "nodes": 0, "edges": 0, "paths_checked": 0}

    if not isinstance(data, dict):
        return ["Top-level JSON must be an object."], warnings, stats

    # 1. Top-level keys
    required_top = [
        "schema_version",
        "meta",
        "example",
        "quick_facts",
        "live_panel",
        "highlights",
        "adaptive_section",
        "repo_map",
        "comparison",
        "roadmap",
    ]
    for key in required_top:
        if key not in data:
            errors.append(f"Missing required top-level field: '{key}'")
    if errors:
        return errors, warnings, stats

    if data.get("schema_version") != "1.0":
        errors.append(f"schema_version must be '1.0', got {data.get('schema_version')!r}")

    # 2. Meta
    meta = data["meta"]
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
        return errors, warnings, stats

    mode = meta.get("mode")
    if mode not in ("learning", "product"):
        errors.append(f"meta.mode must be 'learning' or 'product', got {mode!r}")

    for field in ("repo_slug", "repo_name", "commit", "badge_letter", "brand_title", "hero_title", "hero_lead"):
        if not is_nonempty_str(meta.get(field)):
            errors.append(f"meta.{field} must be a non-empty string")

    pills = meta.get("pills")
    if not isinstance(pills, list) or not (2 <= len(pills) <= 5):
        errors.append("meta.pills must be an array of 2..5 objects")
    else:
        for i, p in enumerate(pills):
            if not isinstance(p, dict) or not is_nonempty_str(p.get("text")) or p.get("tone") not in ALLOWED_TONES:
                errors.append(f"meta.pills[{i}] must have non-empty text and valid tone")

    # 3. Example
    ex = data["example"]
    if not isinstance(ex, dict) or not is_nonempty_str(ex.get("label")):
        errors.append("example.label must be a non-empty string")
    ex_steps = ex.get("steps") if isinstance(ex, dict) else None
    if not isinstance(ex_steps, list) or len(ex_steps) != 3:
        errors.append("example.steps must have exactly 3 steps (input -> process -> output)")
    else:
        for i, s in enumerate(ex_steps):
            if not isinstance(s, dict) or not is_nonempty_str(s.get("title")) or not is_nonempty_str(s.get("body")):
                errors.append(f"example.steps[{i}] must have non-empty title and body")

    # 4. Quick facts
    facts = data["quick_facts"]
    if not isinstance(facts, list) or len(facts) != 4:
        errors.append("quick_facts must have exactly 4 cards")
    else:
        for i, f in enumerate(facts):
            if not isinstance(f, dict) or not all(is_nonempty_str(f.get(k)) for k in ("k", "v", "d")):
                errors.append(f"quick_facts[{i}] must have non-empty k, v, d")

    # Path collector for repo verification
    repo_paths_to_check: list[tuple[str, str]] = []

    # 5. Live panel
    lp = data["live_panel"]
    if not isinstance(lp, dict) or not is_nonempty_str(lp.get("title")) or not is_nonempty_str(lp.get("subtitle")):
        errors.append("live_panel must have non-empty title and subtitle")
    flows = lp.get("flows") if isinstance(lp, dict) else None
    if not isinstance(flows, list) or not (1 <= len(flows) <= 3):
        errors.append("live_panel.flows must be an array of 1..3 flows")
    else:
        stats["flows"] = len(flows)
        flow_ids: set[str] = set()
        for fi, flow in enumerate(flows):
            if not isinstance(flow, dict):
                errors.append(f"live_panel.flows[{fi}] must be an object")
                continue
            fid = flow.get("id")
            if not is_nonempty_str(fid) or fid in flow_ids:
                errors.append(f"live_panel.flows[{fi}].id missing or duplicate: {fid!r}")
            else:
                flow_ids.add(fid)
            for k in ("tab_label", "canvas_title", "summary_pill"):
                if not is_nonempty_str(flow.get(k)):
                    errors.append(f"live_panel.flows[{fi}].{k} must be non-empty")

            nodes = flow.get("nodes")
            node_ids: set[str] = set()
            if not isinstance(nodes, list) or not (4 <= len(nodes) <= 6):
                errors.append(f"live_panel.flows[{fi}].nodes must contain 4..6 nodes")
            else:
                stats["nodes"] += len(nodes)
                for ni, n in enumerate(nodes):
                    if not isinstance(n, dict):
                        errors.append(f"flows[{fi}].nodes[{ni}] must be an object")
                        continue
                    nid = n.get("id")
                    if not is_nonempty_str(nid) or nid in node_ids:
                        errors.append(f"flows[{fi}].nodes[{ni}].id missing or duplicate: {nid!r}")
                    else:
                        node_ids.add(nid)
                    if n.get("accent") not in ALLOWED_ACCENTS:
                        errors.append(f"flows[{fi}].nodes[{ni}].accent invalid: {n.get('accent')!r}")
                    if "slot" in n and n["slot"] not in ALLOWED_SLOTS:
                        errors.append(f"flows[{fi}].nodes[{ni}].slot invalid: {n.get('slot')!r}")
                    for k in ("title", "sub", "role"):
                        if not is_nonempty_str(n.get(k)):
                            errors.append(f"flows[{fi}].nodes[{ni}].{k} must be non-empty")
                    # Visual width check to prevent SVG box overflow
                    is_wide = (
                        n.get("slot") == "bottom-wide"
                        or (isinstance(n.get("w"), (int, float)) and n["w"] >= 500)
                        or (len(nodes) == 6 and ni == 5 and "slot" not in n and "w" not in n)
                    )
                    max_title_w = 78 if is_wide else 28
                    max_sub_w = 96 if is_wide else 34
                    if is_nonempty_str(n.get("title")) and visual_width(n["title"]) > max_title_w:
                        warnings.append(
                            f"flows[{fi}].nodes[{ni}].title may overflow SVG box "
                            f"(width={visual_width(n['title']):.1f} > {max_title_w}): {n['title']!r}"
                        )
                    if is_nonempty_str(n.get("sub")) and visual_width(n["sub"]) > max_sub_w:
                        warnings.append(
                            f"flows[{fi}].nodes[{ni}].sub may overflow SVG box "
                            f"(width={visual_width(n['sub']):.1f} > {max_sub_w}): {n['sub']!r}"
                        )
                    nfiles = n.get("files")
                    if not isinstance(nfiles, list) or not (1 <= len(nfiles) <= 5):
                        errors.append(f"flows[{fi}].nodes[{ni}].files must have 1..5 paths")
                    else:
                        for fp in nfiles:
                            if not is_nonempty_str(fp):
                                errors.append(f"flows[{fi}].nodes[{ni}].files contains empty path")
                            else:
                                repo_paths_to_check.append((f"flows[{fi}].nodes[{ni}].files", fp))

            edges = flow.get("edges")
            edge_ids: set[str] = set()
            if not isinstance(edges, list) or not (3 <= len(edges) <= 9):
                errors.append(f"live_panel.flows[{fi}].edges must contain 3..9 edges")
            else:
                stats["edges"] += len(edges)
                for ei, e in enumerate(edges):
                    if not isinstance(e, dict):
                        errors.append(f"flows[{fi}].edges[{ei}] must be an object")
                        continue
                    eid = e.get("id")
                    if not is_nonempty_str(eid) or eid in edge_ids:
                        errors.append(f"flows[{fi}].edges[{ei}].id missing or duplicate: {eid!r}")
                    else:
                        edge_ids.add(eid)
                    if e.get("from") not in node_ids:
                        errors.append(f"flows[{fi}].edges[{ei}].from unknown node: {e.get('from')!r}")
                    if e.get("to") not in node_ids:
                        errors.append(f"flows[{fi}].edges[{ei}].to unknown node: {e.get('to')!r}")
                    if not is_nonempty_str(e.get("label")):
                        errors.append(f"flows[{fi}].edges[{ei}].label must be non-empty")
                    elif visual_width(e["label"]) > 20:
                        warnings.append(
                            f"flows[{fi}].edges[{ei}].label is long ({e['label']!r}); keep <= 8 CJK chars"
                        )

            steps = flow.get("steps")
            if not isinstance(steps, list) or not (4 <= len(steps) <= 8):
                errors.append(f"live_panel.flows[{fi}].steps must contain 4..8 steps")
            else:
                for si, st in enumerate(steps):
                    if not isinstance(st, dict):
                        errors.append(f"flows[{fi}].steps[{si}] must be an object")
                        continue
                    if st.get("node") not in node_ids:
                        errors.append(f"flows[{fi}].steps[{si}].node unknown: {st.get('node')!r}")
                    if st.get("edge") not in edge_ids:
                        errors.append(f"flows[{fi}].steps[{si}].edge unknown: {st.get('edge')!r}")
                    for k in ("tag", "file", "title", "desc"):
                        if not is_nonempty_str(st.get(k)):
                            errors.append(f"flows[{fi}].steps[{si}].{k} must be non-empty")

    # 6. Highlights (Top 3 gems)
    hl = data["highlights"]
    if not isinstance(hl, dict) or not is_nonempty_str(hl.get("title")) or not is_nonempty_str(hl.get("subtitle")):
        errors.append("highlights must have non-empty title and subtitle")
    hl_items = hl.get("items") if isinstance(hl, dict) else None
    if not isinstance(hl_items, list) or len(hl_items) != 3:
        errors.append("highlights.items must contain exactly 3 design highlights")
    else:
        for i, item in enumerate(hl_items):
            if not isinstance(item, dict):
                errors.append(f"highlights.items[{i}] must be an object")
                continue
            for k in ("title", "oneliner", "why_title", "why_body", "copy_title", "copy_body"):
                if not is_nonempty_str(item.get(k)):
                    errors.append(f"highlights.items[{i}].{k} must be non-empty")
            sfiles = item.get("source_files")
            if not isinstance(sfiles, list) or not sfiles:
                errors.append(f"highlights.items[{i}].source_files must be a non-empty list")
            else:
                for fp in sfiles:
                    if is_nonempty_str(fp):
                        repo_paths_to_check.append((f"highlights.items[{i}].source_files", fp))
            for fp in item.get("doc_refs") or []:
                if is_nonempty_str(fp):
                    repo_paths_to_check.append((f"highlights.items[{i}].doc_refs", fp))

    # 7. Adaptive section
    ad = data["adaptive_section"]
    if not isinstance(ad, dict):
        errors.append("adaptive_section must be an object")
    else:
        for k in ("nav_label", "kicker", "title", "subtitle"):
            if not is_nonempty_str(ad.get(k)):
                errors.append(f"adaptive_section.{k} must be non-empty")
        if mode == "learning":
            stages = ad.get("stages")
            if not isinstance(stages, list) or len(stages) < 3:
                errors.append("learning mode requires adaptive_section.stages (>= 3 items)")
            mtabs = ad.get("metric_tabs")
            if not isinstance(mtabs, list) or len(mtabs) < 1:
                errors.append("learning mode requires adaptive_section.metric_tabs (>= 1 tab)")
            else:
                for ti, tab in enumerate(mtabs):
                    if not isinstance(tab, dict) or not is_nonempty_str(tab.get("id")) or not is_nonempty_str(tab.get("label")):
                        errors.append(f"adaptive_section.metric_tabs[{ti}] missing id/label")
                    bars = tab.get("bars") if isinstance(tab, dict) else None
                    if not isinstance(bars, list) or len(bars) < 2:
                        errors.append(f"adaptive_section.metric_tabs[{ti}].bars must have >= 2 bars")
                    else:
                        for bi, b in enumerate(bars):
                            val = b.get("value") if isinstance(b, dict) else None
                            if not isinstance(val, (int, float)) or not (0 <= val <= 100):
                                errors.append(f"metric_tabs[{ti}].bars[{bi}].value must be 0..100")
            insights = ad.get("insights")
            if not isinstance(insights, list) or len(insights) < 1:
                errors.append("learning mode requires adaptive_section.insights (>= 1 item)")
        elif mode == "product":
            journey = ad.get("journey")
            if not isinstance(journey, list) or len(journey) < 3:
                errors.append("product mode requires adaptive_section.journey (>= 3 steps)")
            else:
                for ji, j in enumerate(journey):
                    if isinstance(j, dict):
                        for fp in j.get("source_files") or []:
                            if is_nonempty_str(fp):
                                repo_paths_to_check.append((f"adaptive_section.journey[{ji}].source_files", fp))
            btabs = ad.get("boundary_tabs")
            if not isinstance(btabs, list) or len(btabs) < 2:
                errors.append("product mode requires adaptive_section.boundary_tabs (>= 2 tabs)")
            else:
                for ti, tab in enumerate(btabs):
                    items = tab.get("items") if isinstance(tab, dict) else None
                    if not isinstance(items, list) or len(items) < 2:
                        errors.append(f"adaptive_section.boundary_tabs[{ti}].items must have >= 2 items")

    # 8. Repo map
    rm = data["repo_map"]
    if not isinstance(rm, dict) or not is_nonempty_str(rm.get("title")) or not is_nonempty_str(rm.get("subtitle")):
        errors.append("repo_map must have non-empty title and subtitle")
    else:
        for col_name in ("core", "ext", "skip"):
            col = rm.get(col_name)
            if not isinstance(col, dict) or not is_nonempty_str(col.get("title")) or not is_nonempty_str(col.get("badge")):
                errors.append(f"repo_map.{col_name} must have non-empty title and badge")
                continue
            if visual_width(col["badge"]) > 16:
                warnings.append(f"repo_map.{col_name}.badge may wrap ({col['badge']!r}); keep concise")
            items = col.get("items")
            if not isinstance(items, list) or not items:
                errors.append(f"repo_map.{col_name}.items must be non-empty")
                continue
            for ii, it in enumerate(items):
                if not isinstance(it, dict) or not is_nonempty_str(it.get("name")) or not is_nonempty_str(it.get("role")):
                    errors.append(f"repo_map.{col_name}.items[{ii}] must have name and role")
                    continue
                for fp in it.get("files") or []:
                    if is_nonempty_str(fp):
                        repo_paths_to_check.append((f"repo_map.{col_name}.items[{ii}].files", fp))

    # 9. Comparison
    comp = data["comparison"]
    if not isinstance(comp, dict):
        errors.append("comparison must be an object")
    else:
        cols = comp.get("columns")
        if not isinstance(cols, list) or len(cols) != 5:
            errors.append("comparison.columns must have exactly 5 column headers")
        rows = comp.get("rows")
        if not isinstance(rows, list) or not (3 <= len(rows) <= 6):
            errors.append("comparison.rows must have 3..6 rows")
        else:
            for ri, row in enumerate(rows):
                if not isinstance(row, dict) or not is_nonempty_str(row.get("name")) or not is_nonempty_str(row.get("tag")):
                    errors.append(f"comparison.rows[{ri}] must have name and tag")
                cells = row.get("cells") if isinstance(row, dict) else None
                if not isinstance(cells, list) or len(cells) != 4:
                    errors.append(f"comparison.rows[{ri}].cells must have exactly 4 strings")

    # 10. Roadmap
    road = data["roadmap"]
    if not isinstance(road, dict):
        errors.append("roadmap must be an object")
    else:
        rsteps = road.get("steps")
        if not isinstance(rsteps, list) or not (3 <= len(rsteps) <= 6):
            errors.append("roadmap.steps must have 3..6 items")
        else:
            for si, st in enumerate(rsteps):
                if not isinstance(st, dict):
                    errors.append(f"roadmap.steps[{si}] must be an object")
                    continue
                for k in ("label", "desc", "time"):
                    if not is_nonempty_str(st.get(k)):
                        errors.append(f"roadmap.steps[{si}].{k} must be non-empty")
                sfiles = st.get("files")
                if not isinstance(sfiles, list) or not sfiles:
                    errors.append(f"roadmap.steps[{si}].files must be non-empty")
                else:
                    for fp in sfiles:
                        if is_nonempty_str(fp):
                            repo_paths_to_check.append((f"roadmap.steps[{si}].files", fp))
        qs = road.get("quickstart")
        if not isinstance(qs, dict) or not is_nonempty_str(qs.get("title")) or not is_nonempty_str(qs.get("cmd")):
            errors.append("roadmap.quickstart must have non-empty title and cmd")

    # 11. Real repository path existence verification
    if repo_root is not None:
        if not repo_root.exists() or not repo_root.is_dir():
            errors.append(f"--repo directory does not exist: {repo_root}")
        else:
            seen_checks: set[tuple[str, str]] = set()
            for loc, fp in repo_paths_to_check:
                key = (loc, fp)
                if key in seen_checks:
                    continue
                seen_checks.add(key)
                stats["paths_checked"] += 1
                ok, reason = check_repo_path(repo_root, fp)
                if not ok:
                    errors.append(f"[repo-path] {loc}: {reason}")

    # 12. Credential / secret hygiene check
    for loc, txt in collect_strings(data):
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                errors.append(f"[secret-hygiene] Possible credential detected at {loc}")
                break

    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a repo-speed-guide JSON file.")
    parser.add_argument("--input", "-i", required=True, type=Path, help="Path to guide JSON")
    parser.add_argument("--repo", "-r", type=Path, default=None, help="Path to target repo root for real path checks")
    parser.add_argument("--strict-warnings", action="store_true", help="Fail if warnings are present")
    args = parser.parse_args()

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: Failed to parse JSON {args.input}: {exc}", file=sys.stderr)
        return 1

    errors, warnings, stats = validate_data(data, args.repo)

    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)

    if errors or (args.strict_warnings and warnings):
        print(
            f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s) "
            f"(checked {stats['paths_checked']} repo paths).",
            file=sys.stderr,
        )
        return 1

    print(
        f"OK: valid {data['meta']['mode']} guide JSON "
        f"({stats['flows']} flows, {stats['nodes']} nodes, {stats['edges']} edges, "
        f"{stats['paths_checked']} repo paths verified, {len(warnings)} warnings)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
