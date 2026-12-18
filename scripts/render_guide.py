#!/usr/bin/env python3
"""Deterministic single-file offline HTML renderer for repo-speed-guide.

Visual direction: Warm Editorial Monograph (inspired by Anthropic & Cursor DESIGN.md tokens,
audited against impeccable craft-floor & distill anti-slop rules).
Zero external dependencies (Python 3.9+ standard library only).
Zero external network requests in rendered HTML (no CDN fonts, CSS, or scripts).
Supports both Chinese ("zh") and English ("en") UI chrome via meta.lang.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

SLOT_GEOMETRY: dict[str, dict[str, int]] = {
    "top-left": {"x": 24, "y": 32, "w": 204, "h": 78},
    "top-mid": {"x": 324, "y": 32, "w": 204, "h": 78},
    "top-right": {"x": 624, "y": 32, "w": 204, "h": 78},
    "mid-right": {"x": 624, "y": 192, "w": 204, "h": 78},
    "mid-mid": {"x": 324, "y": 192, "w": 204, "h": 78},
    "mid-left": {"x": 24, "y": 192, "w": 204, "h": 78},
    "bottom-wide": {"x": 24, "y": 344, "w": 804, "h": 72},
}

DEFAULT_SLOT_ORDERS: dict[int, list[str]] = {
    4: ["top-left", "top-right", "mid-right", "bottom-wide"],
    5: ["top-left", "top-mid", "top-right", "mid-mid", "bottom-wide"],
    6: ["top-left", "top-mid", "top-right", "mid-right", "mid-mid", "bottom-wide"],
}

# Restrained warm editorial semantic tones (no rainbow clutter)
TONE_TO_TAG = {
    "blue": "tag-accent",
    "green": "tag-sage",
    "amber": "tag-ochre",
    "purple": "tag-ink",
    "red": "tag-rust",
    "neutral": "tag-neutral",
}

TONE_TO_BAR_COLOR = {
    "blue": "var(--accent)",
    "green": "var(--sage)",
    "amber": "var(--ochre)",
    "purple": "var(--ink)",
    "red": "var(--rust)",
    "neutral": "var(--ink-muted)",
}

UI_STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "html_lang": "zh-CN",
        "nav_overview": "30秒速览",
        "nav_live": "活架构面板",
        "nav_highlights": "3大亮点",
        "nav_map": "仓库地图",
        "nav_compare": "同类对比",
        "nav_roadmap": "30分钟读码",
        "theme_to_dark": "暖暗版",
        "theme_to_light": "暖浅版",
        "prev_step": "←",
        "next_step": "→",
        "pause": "暂停",
        "play": "继续",
        "live_running": "实时流转中",
        "live_paused": "已暂停",
        "canvas_hint": "点击任意模块方框，下方同步查看职责与真实源码路径",
        "canvas_badge_suffix": "模块 · 零代码墙",
        "narration_title": "白话运转旁白",
        "step_fmt": "第 {i} / {n} 步",
        "inspector_label": "当前聚焦模块",
        "expand_all": "全部展开",
        "collapse_all": "全部收起",
        "toggle_open": "收起",
        "toggle_closed": "展开深挖",
        "source_prefix": "关键源码：",
        "doc_prefix": "关联文档：",
        "mode_learning": "学习与演进型",
        "mode_product": "产品与工具型",
        "footer_verified": "全部事实与源码路径核对自",
        "footer_offline": "100% 离线单文件 HTML",
        "default_title_suffix": "3 分钟仓库速成可视化解读",
    },
    "en": {
        "html_lang": "en",
        "nav_overview": "30s Overview",
        "nav_live": "Live Panel",
        "nav_highlights": "Top 3 Gems",
        "nav_map": "Repo Map",
        "nav_compare": "Comparison",
        "nav_roadmap": "30-Min Read",
        "theme_to_dark": "Warm Dark",
        "theme_to_light": "Warm Paper",
        "prev_step": "←",
        "next_step": "→",
        "pause": "Pause",
        "play": "Play",
        "live_running": "Live flow",
        "live_paused": "Paused",
        "canvas_hint": "Click any module box to inspect its role and verified source paths below",
        "canvas_badge_suffix": "modules · zero code walls",
        "narration_title": "Plain-English Narration",
        "step_fmt": "Step {i} / {n}",
        "inspector_label": "Selected Module",
        "expand_all": "Expand All",
        "collapse_all": "Collapse All",
        "toggle_open": "Collapse",
        "toggle_closed": "Deep Dive",
        "source_prefix": "Key source: ",
        "doc_prefix": "Docs: ",
        "mode_learning": "Learning / Research",
        "mode_product": "Product / Tool",
        "footer_verified": "All facts and file paths verified against",
        "footer_offline": "100% offline single-file HTML",
        "default_title_suffix": "3-Minute Visual Repo Guide",
    },
}


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def render_inline_md(text: str) -> str:
    """Safely render minimal inline markdown (`code`, **bold**, *em*) after full HTML escaping."""
    escaped = esc(text)
    code_tokens: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for inline <script> embedding."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def resolve_flow_geometry(flow: dict[str, Any]) -> dict[str, Any]:
    """Fill deterministic node coordinates and clean orthogonal edges when omitted."""
    nodes_in = flow["nodes"]
    default_slots = DEFAULT_SLOT_ORDERS.get(len(nodes_in), DEFAULT_SLOT_ORDERS[6])
    resolved_nodes: list[dict[str, Any]] = []
    node_map: dict[str, dict[str, Any]] = {}

    for idx, n in enumerate(nodes_in):
        slot = n.get("slot") or default_slots[min(idx, len(default_slots) - 1)]
        geo = SLOT_GEOMETRY.get(slot, SLOT_GEOMETRY["top-left"])
        rn = {
            "id": n["id"],
            "x": int(n.get("x", geo["x"])),
            "y": int(n.get("y", geo["y"])),
            "w": int(n.get("w", geo["w"])),
            "h": int(n.get("h", geo["h"])),
            "accent": n["accent"],
            "title": n["title"],
            "sub": n["sub"],
            "role": n["role"],
            "files": list(n["files"]),
        }
        resolved_nodes.append(rn)
        node_map[rn["id"]] = rn

    resolved_edges: list[dict[str, Any]] = []
    for e in flow["edges"]:
        re_item: dict[str, Any] = {
            "id": e["id"],
            "from": e["from"],
            "to": e["to"],
            "label": e["label"],
        }
        if e.get("dashed"):
            re_item["dashed"] = True

        if e.get("path") and e.get("lx") is not None and e.get("ly") is not None:
            re_item["path"] = e["path"]
            re_item["lx"] = e["lx"]
            re_item["ly"] = e["ly"]
        else:
            src = node_map[e["from"]]
            dst = node_map[e["to"]]
            path, lx, ly = auto_route_edge(src, dst)
            re_item["path"] = e.get("path") or path
            re_item["lx"] = e.get("lx") if e.get("lx") is not None else lx
            re_item["ly"] = e.get("ly") if e.get("ly") is not None else ly
        resolved_edges.append(re_item)

    return {
        "id": flow["id"],
        "tab_label": flow["tab_label"],
        "title": flow["canvas_title"],
        "pill": flow["summary_pill"],
        "nodes": resolved_nodes,
        "edges": resolved_edges,
        "steps": flow["steps"],
    }


def auto_route_edge(src: dict[str, Any], dst: dict[str, Any]) -> tuple[str, int, int]:
    """Compute a clean orthogonal SVG path and non-overlapping label midpoint."""
    sx, sy, sw, sh = src["x"], src["y"], src["w"], src["h"]
    dx, dy, dw, dh = dst["x"], dst["y"], dst["w"], dst["h"]
    scx, scy = sx + sw // 2, sy + sh // 2
    dcx, dcy = dx + dw // 2, dy + dh // 2

    if abs(sy - dy) <= 20:
        if sx < dx:
            x1, y1 = sx + sw, scy
            x2, y2 = dx, dcy
            return f"M {x1} {y1} L {x2} {y2}", (x1 + x2) // 2, y1 - 16
        else:
            x1, y1 = sx, scy
            x2, y2 = dx + dw, dcy
            return f"M {x1} {y1} L {x2} {y2}", (x1 + x2) // 2, y1 - 16

    if dw >= 500 and sy < dy:
        if 260 <= scx <= 580:
            x = scx
            y1, y2 = sy + sh, dy
            return f"M {x} {y1} L {x} {y2}", x, (y1 + y2) // 2
        if sy < 150 and sx >= 520:
            y_start = scy
            lane_x = sx + sw + 14
            mid_y = dy - 30
            x2 = min(dx + dw - 180, sx + sw - 160)
            return (
                f"M {sx + sw} {y_start} L {lane_x} {y_start} L {lane_x} {mid_y} L {x2} {mid_y} L {x2} {dy}",
                (lane_x + x2) // 2 - 20,
                mid_y,
            )
        x1 = sx + sw - 34
        y1 = sy + sh
        mid_y = dy - 32
        x2 = min(dx + dw - 180, x1 - 160)
        return (
            f"M {x1} {y1} L {x1} {mid_y} L {x2} {mid_y} L {x2} {dy}",
            (x1 + x2) // 2,
            mid_y,
        )

    if sw >= 500 and sy > dy:
        x = dcx
        y1, y2 = sy, dy + dh
        return f"M {x} {y1} L {x} {y2}", x, (y1 + y2) // 2

    if abs(scx - dcx) <= 24:
        x = scx
        y1, y2 = (sy + sh, dy) if sy < dy else (sy, dy + dh)
        return f"M {x} {y1} L {x} {y2}", x, (y1 + y2) // 2

    y1, y2 = (sy + sh, dy) if sy < dy else (sy, dy + dh)
    mid_y = (y1 + y2) // 2
    return f"M {scx} {y1} L {scx} {mid_y} L {dcx} {mid_y} L {dcx} {y2}", (scx + dcx) // 2, mid_y


def render_adaptive_section(mode: str, ad: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    if mode == "learning":
        stages_html = []
        for st in ad["stages"]:
            deferred_cls = " deferred" if st.get("deferred") else ""
            tag_cls = TONE_TO_TAG.get(st.get("tone", "neutral"), "tag-neutral")
            stages_html.append(
                f"""        <div class="timeline-row{deferred_cls}">
          <span class="row-badge {tag_cls} mono">{esc(st['badge'])}</span>
          <div class="timeline-body">
            <div class="row-title">{render_inline_md(st['name'])}</div>
            <div class="row-desc">{render_inline_md(st['desc'])}</div>
          </div>
        </div>"""
            )

        tabs_html = []
        metrics_payload: dict[str, list[dict[str, Any]]] = {}
        for idx, tab in enumerate(ad["metric_tabs"]):
            active = " active" if idx == 0 else ""
            tabs_html.append(
                f'          <button class="seg-btn{active}" data-metric="{esc(tab["id"])}" type="button">{esc(tab["label"])}</button>'
            )
            metrics_payload[tab["id"]] = [
                {
                    "label": b["label"],
                    "val": b["value"],
                    "text": b["text"],
                    "color": TONE_TO_BAR_COLOR.get(b.get("tone", "blue"), "var(--accent)"),
                }
                for b in tab["bars"]
            ]

        insights_html = [
            f'          <div class="insight-row"><strong>{esc(ins["lead"])}</strong>{render_inline_md(ins["body"])}</div>'
            for ins in ad.get("insights", [])
        ]

        section_html = f"""  <section class="editorial-section" id="adaptive">
    <div class="sec-head">
      <h2>{esc(ad['title'])}</h2>
      <p>{render_inline_md(ad['subtitle'])}</p>
    </div>

    <div class="split-editorial">
      <div class="timeline-list">
{chr(10).join(stages_html)}
      </div>

      <div class="side-panel">
        <div class="side-panel-head">
          <h3>{esc(ad.get('metrics_title', 'Key Metrics'))}</h3>
          <p>{render_inline_md(ad.get('metrics_note', ''))}</p>
        </div>

        <div class="seg-bar" id="metric-tabs">
{chr(10).join(tabs_html)}
        </div>

        <div class="bars" id="metric-bars"></div>

        <div class="insight-stack">
{chr(10).join(insights_html)}
        </div>
      </div>
    </div>
  </section>"""
        return section_html, {"kind": "learning", "defaultTab": ad["metric_tabs"][0]["id"], "metrics": metrics_payload}

    journey_html = []
    for idx, step in enumerate(ad["journey"]):
        active = " active" if idx == 0 else ""
        tag_cls = TONE_TO_TAG.get(step.get("tone", "neutral"), "tag-neutral")
        chips = step.get("chips") or []
        chips_markup = "".join(f'<span class="inline-chip mono">{render_inline_md(c)}</span>' for c in chips)
        meta_block = f'\n            <div class="chip-row">{chips_markup}</div>' if chips_markup else ""
        journey_html.append(
            f"""        <div class="journey-row{active}" data-step="{idx}" tabindex="0" role="button">
          <span class="row-badge {tag_cls} mono">{esc(step['badge'])}</span>
          <div class="timeline-body">
            <div class="row-title">{render_inline_md(step['name'])}</div>
            <div class="row-desc">{render_inline_md(step['desc'])}</div>{meta_block}
          </div>
        </div>"""
        )

    btabs_html = []
    boundaries_payload: dict[str, list[dict[str, Any]]] = {}
    for idx, tab in enumerate(ad["boundary_tabs"]):
        active = " active" if idx == 0 else ""
        btabs_html.append(
            f'          <button class="seg-btn{active}" data-bound="{esc(tab["id"])}" type="button">{esc(tab["label"])}</button>'
        )
        boundaries_payload[tab["id"]] = [
            {
                "title": it["title"],
                "badge": it["badge"],
                "badgeClass": TONE_TO_TAG.get(it.get("badge_tone", "neutral"), "tag-neutral"),
                "desc": it["desc"],
            }
            for it in tab["items"]
        ]

    section_html = f"""  <section class="editorial-section" id="adaptive">
    <div class="sec-head">
      <h2>{esc(ad['title'])}</h2>
      <p>{render_inline_md(ad['subtitle'])}</p>
    </div>

    <div class="split-editorial">
      <div class="journey-list" id="journey-list">
{chr(10).join(journey_html)}
      </div>

      <div class="side-panel">
        <div class="side-panel-head">
          <h3>{esc(ad.get('boundaries_title', 'Dependencies & Boundaries'))}</h3>
          <p>{render_inline_md(ad.get('boundaries_note', ''))}</p>
        </div>

        <div class="seg-bar" id="bound-tabs">
{chr(10).join(btabs_html)}
        </div>

        <div class="bound-list" id="bound-list"></div>
      </div>
    </div>
  </section>"""
    return section_html, {"kind": "product", "defaultTab": ad["boundary_tabs"][0]["id"], "boundaries": boundaries_payload}


def render_map_column(col: dict[str, Any], col_cls: str, tag_cls: str) -> str:
    mods = []
    for item in col["items"]:
        files = item.get("files") or []
        chips_html = ""
        if files:
            chips = "".join(f'<span class="file-chip mono">{esc(f)}</span>' for f in files)
            chips_html = f'\n          <div class="file-chips">{chips}</div>'
        mods.append(
            f"""        <div class="map-item">
          <div class="map-item-name">{render_inline_md(item['name'])}</div>
          <div class="map-item-role">{render_inline_md(item['role'])}</div>{chips_html}
        </div>"""
        )
    return f"""      <div class="map-col {col_cls}">
        <div class="map-col-head">
          <span class="map-col-title">{esc(col['title'])}</span>
          <span class="tag {tag_cls}">{esc(col['badge'])}</span>
        </div>
        <div class="map-items">
{chr(10).join(mods)}
        </div>
      </div>"""


def render_html(data: dict[str, Any]) -> str:
    meta = data["meta"]
    mode = meta["mode"]
    lang = meta.get("lang", "zh")
    ui = UI_STRINGS.get(lang, UI_STRINGS["zh"])
    theme_default = meta.get("theme_default", "light")
    theme_btn_label = ui["theme_to_dark"] if theme_default == "light" else ui["theme_to_light"]
    page_title = meta.get("page_title") or f"{meta['repo_name']} — {ui['default_title_suffix']}"

    pills_html = "\n".join(
        f'        <span class="meta-pill">{esc(p["text"])}</span>'
        for p in meta["pills"]
    )

    ex = data["example"]
    ex_cols = []
    for st in ex["steps"]:
        ex_cols.append(
            f"""        <div class="ex-col">
          <div class="ex-label">{esc(st['title'])}</div>
          <div class="ex-val">{render_inline_md(st['body'])}</div>
        </div>"""
        )

    facts_html = "\n".join(
        f"""      <div class="fact-col">
        <div class="fact-k">{esc(f['k'])}</div>
        <div class="fact-v">{render_inline_md(f['v'])}</div>
        <div class="fact-d">{render_inline_md(f['d'])}</div>
      </div>"""
        for f in data["quick_facts"]
    )

    lp = data["live_panel"]
    resolved_flows = [resolve_flow_geometry(f) for f in lp["flows"]]
    flows_by_id = {f["id"]: f for f in resolved_flows}
    first_flow = resolved_flows[0]
    flow_tabs_html = "\n".join(
        f'          <button class="flow-btn{" active" if idx == 0 else ""}" data-flow="{esc(f["id"])}" type="button">{esc(f["tab_label"])}</button>'
        for idx, f in enumerate(resolved_flows)
    )

    hl = data["highlights"]
    gem_items = []
    for idx, item in enumerate(hl["items"]):
        src_chips = " · ".join(f"<code>{esc(p)}</code>" for p in item["source_files"])
        doc_refs = item.get("doc_refs") or []
        doc_span = (
            f'<span>{esc(ui["doc_prefix"])}{" · ".join(f"<code>{esc(p)}</code>" for p in doc_refs)}</span>'
            if doc_refs
            else ""
        )
        gem_items.append(
            f"""      <details class="gem-card">
        <summary>
          <span class="gem-idx mono">0{idx + 1}</span>
          <div class="gem-head">
            <h3 class="gem-title">{esc(item['title'])}</h3>
            <p class="gem-oneliner">{render_inline_md(item['oneliner'])}</p>
          </div>
          <span class="gem-toggle"></span>
        </summary>
        <div class="gem-detail">
          <div class="gem-cols">
            <div class="gem-col">
              <h4>{esc(item['why_title'])}</h4>
              <p>{render_inline_md(item['why_body'])}</p>
            </div>
            <div class="gem-col">
              <h4>{esc(item['copy_title'])}</h4>
              <p>{render_inline_md(item['copy_body'])}</p>
            </div>
          </div>
          <div class="gem-footer">
            <span>{esc(ui['source_prefix'])}{src_chips}</span>
            {doc_span}
          </div>
        </div>
      </details>"""
        )

    ad = data["adaptive_section"]
    adaptive_html, adaptive_js_data = render_adaptive_section(mode, ad)

    rm = data["repo_map"]
    repo_map_html = "\n".join(
        [
            render_map_column(rm["core"], "col-core", "tag-accent"),
            render_map_column(rm["ext"], "col-ext", "tag-ochre"),
            render_map_column(rm["skip"], "col-skip", "tag-neutral"),
        ]
    )

    comp = data["comparison"]
    col_widths = ["20%", "24%", "21%", "18%", "17%"]
    comp_heads = "\n".join(
        f'            <th style="width:{col_widths[i]};">{esc(c)}</th>'
        for i, c in enumerate(comp["columns"])
    )
    comp_rows = []
    for row in comp["rows"]:
        hl_cls = ' class="highlight-row"' if row.get("highlight") else ""
        cells = "\n".join(f"            <td>{render_inline_md(c)}</td>" for c in row["cells"])
        comp_rows.append(
            f"""          <tr{hl_cls}>
            <td>
              <div class="comp-name">{esc(row['name'])}</div>
              <div class="comp-tag">{esc(row['tag'])}</div>
            </td>
{cells}
          </tr>"""
        )

    road = data["roadmap"]
    read_steps = []
    for idx, st in enumerate(road["steps"]):
        files_inline = " + ".join(f'<code class="mono">{esc(f)}</code>' for f in st["files"])
        extra = f"（{esc(st['label'])}）" if (lang == "zh" and st["label"] not in st["files"]) else (
            f" ({esc(st['label'])})" if st["label"] not in st["files"] else ""
        )
        read_steps.append(
            f"""        <div class="read-row">
          <span class="read-idx mono">0{idx + 1}</span>
          <div class="read-body">
            <div class="read-files">{files_inline}{extra}</div>
            <div class="read-desc">{render_inline_md(st['desc'])}</div>
          </div>
          <span class="read-time mono">{esc(st['time'])}</span>
        </div>"""
        )

    qs = road["quickstart"]
    qs_intros = "\n".join(
        f'        <p class="qs-intro">{render_inline_md(line)}</p>'
        for line in qs["intros"]
    )

    mode_label = ui["mode_learning"] if mode == "learning" else ui["mode_product"]
    version_tag = f" · {esc(meta['version'])}" if meta.get("version") else ""
    initial_step_text = ui["step_fmt"].format(i=1, n=len(first_flow["steps"]))
    initial_live_text = f"{ui['live_running']} · 1 / {len(first_flow['steps'])}"

    payload = {
        "flows": flows_by_id,
        "initialFlow": first_flow["id"],
        "adaptive": adaptive_js_data,
        "ui": {
            "pause": ui["pause"],
            "play": ui["play"],
            "liveRunning": ui["live_running"],
            "livePaused": ui["live_paused"],
            "stepFmt": ui["step_fmt"],
            "inspectorLabel": ui["inspector_label"],
            "expandAll": ui["expand_all"],
            "collapseAll": ui["collapse_all"],
            "themeToDark": ui["theme_to_dark"],
            "themeToLight": ui["theme_to_light"],
        },
    }
    payload_json = safe_json_for_script(payload)

    return f"""<!DOCTYPE html>
<html lang="{esc(ui['html_lang'])}" data-theme="{esc(theme_default)}">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc(page_title)}</title>
<style>
  :root, [data-theme="light"] {{
    --font-display: "Iowan Old Style", "New York", "Songti SC", "Noto Serif SC", Georgia, serif;
    --font-body: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", sans-serif;
    --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;

    --canvas: #faf9f5;
    --surface: #f4f3ec;
    --surface-2: #eceae0;
    --surface-hover: #e6e3d7;
    --ink: #141413;
    --ink-2: #4c4b46;
    --ink-muted: #7a7870;
    --hairline: #dedcd1;
    --hairline-strong: #c5c2b6;

    --accent: #c84918;
    --accent-hover: #b23f13;
    --accent-soft: rgba(200, 73, 24, 0.09);
    --accent-ring: rgba(200, 73, 24, 0.34);
    --sage: #2b7a53;
    --sage-soft: rgba(43, 122, 83, 0.10);
    --ochre: #9a6518;
    --ochre-soft: rgba(154, 101, 24, 0.10);
    --rust: #b83a2d;
    --rust-soft: rgba(184, 58, 45, 0.10);

    --btn-bg: #c84918;
    --btn-fg: #faf9f5;
    --node-bg: #faf9f5;
    --node-active-bg: #fff6f1;
    --wire: #c8c5b8;
    --code-bg: #eeece3;
    --nav-bg: rgba(250, 249, 245, 0.90);
    --pre-bg: #efede5;
    --pre-fg: #141413;
  }}

  [data-theme="dark"] {{
    --font-display: "Iowan Old Style", "New York", "Songti SC", "Noto Serif SC", Georgia, serif;
    --font-body: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", sans-serif;
    --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;

    --canvas: #161513;
    --surface: #1e1d1a;
    --surface-2: #252420;
    --surface-hover: #2c2a25;
    --ink: #f3f1ea;
    --ink-2: #c2bdb2;
    --ink-muted: #8c877d;
    --hairline: #2f2e29;
    --hairline-strong: #45433b;

    --accent: #eb723d;
    --accent-soft: rgba(235, 114, 61, 0.14);
    --accent-ring: rgba(235, 114, 61, 0.42);
    --sage: #55b084;
    --sage-soft: rgba(85, 176, 132, 0.14);
    --ochre: #d9a04a;
    --ochre-soft: rgba(217, 160, 74, 0.14);
    --rust: #e06b5c;
    --rust-soft: rgba(224, 107, 92, 0.14);

    --btn-bg: #f3f1ea;
    --btn-fg: #161513;
    --node-bg: #1a1916;
    --node-active-bg: #29201a;
    --wire: #423f37;
    --code-bg: #252420;
    --nav-bg: rgba(22, 21, 19, 0.90);
    --pre-bg: #100f0d;
    --pre-fg: #f3f1ea;
  }}

  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    background: var(--canvas);
    color: var(--ink);
    font-family: var(--font-body);
    font-size: 15px;
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  ::selection {{
    background: var(--accent-soft);
    color: var(--ink);
  }}
  .mono {{ font-family: var(--font-mono); font-variant-numeric: tabular-nums; }}
  code {{
    font-family: var(--font-mono);
    font-size: 0.87em;
    background: var(--code-bg);
    color: var(--ink);
    padding: 1px 5px;
    border-radius: 4px;
  }}

  /* ── Quiet Top Navigation ── */
  .topnav {{
    position: sticky;
    top: 0;
    z-index: 40;
    background: var(--nav-bg);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--hairline);
  }}
  .topnav-inner {{
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 24px;
    height: 54px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  .brand {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
    font-size: 14px;
    color: var(--ink);
    text-decoration: none;
    white-space: nowrap;
  }}
  .brand-mark {{
    width: 24px;
    height: 24px;
    border-radius: 6px;
    background: var(--accent);
    color: #faf9f5;
    display: grid;
    place-items: center;
    font-family: var(--font-display);
    font-size: 13px;
    font-weight: 600;
  }}
  .nav-links {{
    display: flex;
    align-items: center;
    gap: 2px;
    flex-wrap: wrap;
  }}
  .nav-links a {{
    text-decoration: none;
    color: var(--ink-muted);
    font-size: 12.5px;
    font-weight: 500;
    padding: 5px 10px;
    border-radius: 6px;
    transition: color 140ms ease, background 140ms ease;
  }}
  .nav-links a:hover {{
    color: var(--ink);
    background: var(--surface);
  }}
  .btn {{
    appearance: none;
    border: 1px solid var(--hairline);
    background: var(--surface);
    color: var(--ink-2);
    font-family: inherit;
    font-size: 12.5px;
    font-weight: 500;
    height: 30px;
    padding: 0 11px;
    border-radius: 6px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    transition: border-color 140ms ease, color 140ms ease, background 140ms ease;
  }}
  .btn:hover {{
    border-color: var(--hairline-strong);
    color: var(--ink);
    background: var(--surface-hover);
  }}
  .btn-primary {{
    background: var(--btn-bg);
    color: var(--btn-fg);
    border-color: var(--btn-bg);
  }}
  .btn-primary:hover {{
    background: var(--btn-bg);
    color: var(--btn-fg);
    opacity: 0.9;
  }}

  /* ── Page Container & Editorial Vertical Rhythm ── */
  .container {{
    max-width: 1120px;
    margin: 0 auto;
    padding: 40px 24px 88px;
  }}
  .editorial-section {{
    padding-top: 52px;
    margin-top: 52px;
    border-top: 1px solid var(--hairline);
  }}

  /* ── 1. 30-Second Hero (Flat, typographic, zero box-in-box) ── */
  .hero-meta-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 16px;
  }}
  .repo-id-group {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .repo-slug {{
    font-family: var(--font-mono);
    font-size: 13px;
    color: var(--ink-2);
  }}
  .meta-pills {{
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }}
  .meta-pill {{
    font-size: 11.5px;
    font-weight: 500;
    color: var(--ink-2);
    background: var(--surface);
    border: 1px solid var(--hairline);
    padding: 2px 9px;
    border-radius: 999px;
  }}
  .hero h1 {{
    margin: 0 0 12px;
    font-family: var(--font-display);
    font-size: 36px;
    line-height: 1.18;
    font-weight: 500;
    letter-spacing: -0.018em;
    color: var(--ink);
    max-width: 28ch;
  }}
  .hero-lead {{
    margin: 0 0 26px;
    font-size: 16px;
    line-height: 1.65;
    color: var(--ink-2);
    max-width: 72ch;
  }}
  .example-strip {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    border-top: 1px solid var(--hairline);
    border-bottom: 1px solid var(--hairline);
    margin-bottom: 20px;
  }}
  .ex-col {{
    padding: 15px 18px 15px 0;
  }}
  .ex-col + .ex-col {{
    padding-left: 18px;
    border-left: 1px solid var(--hairline);
  }}
  .ex-label {{
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink-muted);
    margin-bottom: 5px;
  }}
  .ex-val {{
    font-size: 13.5px;
    line-height: 1.55;
    color: var(--ink);
  }}

  .facts-strip {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 18px;
    padding-top: 4px;
  }}
  .fact-col {{
    min-width: 0;
  }}
  .fact-k {{
    font-size: 11.5px;
    color: var(--ink-muted);
    margin-bottom: 3px;
  }}
  .fact-v {{
    font-size: 15px;
    font-weight: 600;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
    margin-bottom: 2px;
  }}
  .fact-d {{
    font-size: 12px;
    line-height: 1.45;
    color: var(--ink-muted);
  }}

  /* ── Section Header (No uppercase eyebrow kickers!) ── */
  .sec-head {{
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
    margin-bottom: 20px;
  }}
  .sec-head h2 {{
    margin: 0 0 4px;
    font-family: var(--font-display);
    font-size: 25px;
    line-height: 1.24;
    font-weight: 500;
    letter-spacing: -0.012em;
    color: var(--ink);
  }}
  .sec-head p {{
    margin: 0;
    font-size: 14px;
    color: var(--ink-muted);
    max-width: 68ch;
  }}

  /* ── 2. Live Architecture Workbench (Balanced Flat Split, Zero Box-in-Box) ── */
  .panel-controls {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: nowrap;
    margin-bottom: 14px;
  }}
  .flow-switch {{
    display: inline-flex;
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 7px;
    padding: 3px;
    gap: 2px;
    min-width: 0;
    flex-wrap: wrap;
  }}
  .flow-btn {{
    appearance: none;
    border: none;
    background: transparent;
    color: var(--ink-muted);
    font-family: inherit;
    font-size: 12px;
    font-weight: 500;
    padding: 5px 10px;
    border-radius: 5px;
    cursor: pointer;
    transition: background 140ms ease, color 140ms ease;
  }}
  .flow-btn:hover {{ color: var(--ink); }}
  .flow-btn.active {{
    background: var(--canvas);
    color: var(--ink);
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(20, 20, 19, 0.06);
  }}
  .ctrl-group {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }}

  .workbench {{
    display: grid;
    grid-template-columns: minmax(0, 1.56fr) minmax(320px, 1fr);
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    overflow: hidden;
  }}
  .wb-left {{
    display: flex;
    flex-direction: column;
    border-right: 1px solid var(--hairline);
    min-width: 0;
  }}
  .wb-right {{
    display: flex;
    flex-direction: column;
    min-width: 0;
  }}
  .wb-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 16px;
    border-bottom: 1px solid var(--hairline);
    font-size: 12px;
    color: var(--ink-muted);
  }}
  .wb-title-mono {{
    font-family: var(--font-mono);
    font-size: 11.5px;
    color: var(--ink-2);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .live-status {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--ink-2);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }}
  .live-dot {{
    width: 6px;
    height: 6px;
    border-radius: 99px;
    background: var(--sage);
    box-shadow: 0 0 0 3px var(--sage-soft);
  }}
  .live-dot.paused {{
    background: var(--ink-muted);
    box-shadow: none;
  }}

  .svg-stage {{
    padding: 14px 14px 10px;
    flex: 1 1 auto;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--canvas);
  }}
  .svg-stage svg {{
    width: 100%;
    height: auto;
    display: block;
    user-select: none;
  }}
  .node-group {{ cursor: pointer; }}
  .node-group rect.node-box {{
    transition: fill 150ms ease, stroke 150ms ease, stroke-width 150ms ease;
  }}

  .wb-flow-summary {{
    padding: 8px 16px;
    border-top: 1px solid var(--hairline);
    font-size: 11.5px;
    color: var(--ink-muted);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    background: var(--surface);
  }}

  /* Integrated Bottom Inspector Dock — balances left/right column height! */
  .inspector-dock {{
    padding: 14px 16px 16px;
    border-top: 1px solid var(--hairline);
    background: var(--surface-2);
  }}
  .insp-head {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 4px;
  }}
  .insp-title {{
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
  }}
  .insp-sub {{
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--ink-muted);
  }}
  .insp-role {{
    font-size: 12.5px;
    line-height: 1.55;
    color: var(--ink-2);
    margin: 0 0 10px;
  }}
  .file-chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .file-chip {{
    font-size: 11px;
    color: var(--ink-2);
    background: var(--canvas);
    border: 1px solid var(--hairline);
    padding: 2px 7px;
    border-radius: 4px;
  }}

  /* Right column: Clean hairline narrative steps (zero nested step boxes!) */
  .narr-list {{
    display: flex;
    flex-direction: column;
    flex: 1 1 auto;
  }}
  .narr-item {{
    padding: 13px 16px;
    border-bottom: 1px solid var(--hairline);
    cursor: pointer;
    transition: background 140ms ease;
  }}
  .narr-item:last-child {{ border-bottom: none; }}
  .narr-item:hover {{ background: var(--surface-hover); }}
  .narr-item.active {{
    background: var(--accent-soft);
  }}
  .narr-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 3px;
  }}
  .narr-step-tag {{
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 600;
    color: var(--ink-muted);
  }}
  .narr-item.active .narr-step-tag {{ color: var(--accent); }}
  .narr-file {{
    font-size: 10.8px;
    color: var(--ink-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 210px;
  }}
  .narr-title {{
    font-size: 13.5px;
    font-weight: 500;
    color: var(--ink-2);
    line-height: 1.4;
  }}
  .narr-item.active .narr-title {{
    color: var(--ink);
    font-weight: 600;
  }}
  .narr-desc {{
    display: none;
    margin-top: 6px;
    font-size: 12.8px;
    line-height: 1.58;
    color: var(--ink-2);
  }}
  .narr-item.active .narr-desc {{ display: block; }}

  /* ── 3. Collapsible Design Highlights (Clean Hairline Accordion) ── */
  .accordion {{
    border-top: 1px solid var(--hairline);
    border-bottom: 1px solid var(--hairline);
  }}
  details.gem-card {{
    border-bottom: 1px solid var(--hairline);
  }}
  details.gem-card:last-child {{ border-bottom: none; }}
  details.gem-card summary {{
    list-style: none;
    cursor: pointer;
    padding: 18px 4px;
    display: grid;
    grid-template-columns: 36px minmax(0, 1fr) auto;
    align-items: baseline;
    gap: 14px;
    transition: background 140ms ease;
  }}
  details.gem-card summary::-webkit-details-marker {{ display: none; }}
  details.gem-card summary:hover {{ background: var(--surface); }}
  .gem-idx {{
    font-size: 12px;
    font-weight: 600;
    color: var(--accent);
  }}
  .gem-title {{
    margin: 0 0 4px;
    font-size: 15.5px;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.4;
  }}
  .gem-oneliner {{
    margin: 0;
    font-size: 13.5px;
    color: var(--ink-muted);
    line-height: 1.55;
  }}
  .gem-toggle {{
    font-size: 12px;
    font-weight: 500;
    color: var(--ink-muted);
    white-space: nowrap;
  }}
  details.gem-card[open] .gem-toggle {{ color: var(--accent); }}
  details.gem-card .gem-toggle::after {{ content: "{esc(ui['toggle_closed'])}"; }}
  details.gem-card[open] .gem-toggle::after {{ content: "{esc(ui['toggle_open'])}"; }}

  .gem-detail {{
    padding: 4px 4px 22px 50px;
  }}
  .gem-cols {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 24px;
    padding: 16px 18px;
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 8px;
    margin-bottom: 10px;
  }}
  .gem-col h4 {{
    margin: 0 0 6px;
    font-size: 12.5px;
    font-weight: 600;
    color: var(--ink);
  }}
  .gem-col p {{
    margin: 0;
    font-size: 13.2px;
    line-height: 1.6;
    color: var(--ink-2);
  }}
  .gem-footer {{
    display: flex;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--ink-muted);
  }}

  /* ── 4. Mode-Adaptive Split (Timeline/Journey + Metrics/Boundaries) ── */
  .split-editorial {{
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
    gap: 32px;
    align-items: start;
  }}
  .timeline-list, .journey-list {{
    border-top: 1px solid var(--hairline);
  }}
  .timeline-row, .journey-row {{
    display: grid;
    grid-template-columns: 88px minmax(0, 1fr);
    gap: 14px;
    padding: 14px 10px;
    border-bottom: 1px solid var(--hairline);
    align-items: baseline;
  }}
  .journey-row {{
    cursor: pointer;
    transition: background 140ms ease;
  }}
  .journey-row:hover {{ background: var(--surface); }}
  .journey-row.active {{ background: var(--accent-soft); }}
  .timeline-row.deferred {{ opacity: 0.65; }}
  .row-badge {{
    font-size: 11px;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 4px;
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .row-title {{
    font-size: 14px;
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 3px;
  }}
  .row-desc {{
    font-size: 13px;
    line-height: 1.55;
    color: var(--ink-2);
  }}
  .chip-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 7px;
  }}
  .inline-chip {{
    font-size: 11px;
    color: var(--ink-muted);
    background: var(--surface);
    border: 1px solid var(--hairline);
    padding: 1px 6px;
    border-radius: 4px;
  }}

  .tag, .row-badge {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}
  .tag {{
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .tag-accent {{ background: var(--accent-soft); color: var(--accent); }}
  .tag-sage {{ background: var(--sage-soft); color: var(--sage); }}
  .tag-ochre {{ background: var(--ochre-soft); color: var(--ochre); }}
  .tag-rust {{ background: var(--rust-soft); color: var(--rust); }}
  .tag-ink {{ background: var(--surface-2); color: var(--ink); }}
  .tag-neutral {{ background: var(--surface-2); color: var(--ink-muted); }}

  .side-panel {{
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 10px;
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}
  .side-panel-head h3 {{
    margin: 0 0 4px;
    font-size: 15px;
    font-weight: 600;
    color: var(--ink);
  }}
  .side-panel-head p {{
    margin: 0;
    font-size: 12.5px;
    color: var(--ink-muted);
  }}
  .seg-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .seg-btn {{
    appearance: none;
    border: 1px solid var(--hairline);
    background: var(--canvas);
    color: var(--ink-muted);
    font-family: inherit;
    font-size: 12px;
    font-weight: 500;
    padding: 5px 10px;
    border-radius: 6px;
    cursor: pointer;
    transition: all 140ms ease;
  }}
  .seg-btn:hover {{ color: var(--ink); border-color: var(--hairline-strong); }}
  .seg-btn.active {{
    background: var(--btn-bg);
    color: var(--btn-fg);
    border-color: var(--btn-bg);
  }}

  .bars {{
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .bar-meta {{
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 12.5px;
    margin-bottom: 5px;
    color: var(--ink);
  }}
  .bar-track {{
    height: 8px;
    border-radius: 99px;
    background: var(--surface-2);
    overflow: hidden;
  }}
  .bar-fill {{
    height: 100%;
    border-radius: 99px;
    transition: width 260ms ease;
  }}

  .insight-stack {{
    border-top: 1px solid var(--hairline);
    padding-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .insight-row {{
    font-size: 12.8px;
    line-height: 1.55;
    color: var(--ink-2);
  }}
  .insight-row strong {{ color: var(--ink); }}

  .bound-list {{
    display: flex;
    flex-direction: column;
  }}
  .bound-item {{
    padding: 11px 0;
    border-top: 1px solid var(--hairline);
  }}
  .bound-item:first-child {{ border-top: none; padding-top: 0; }}
  .bound-item-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }}
  .bound-item-title {{
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
  }}
  .bound-item-desc {{
    font-size: 12.5px;
    line-height: 1.55;
    color: var(--ink-2);
  }}

  /* ── 5. Denoised Repo Map (3 Hairline Columns, No Nested Boxes) ── */
  .map-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    border-top: 1px solid var(--hairline);
    border-bottom: 1px solid var(--hairline);
  }}
  .map-col {{
    padding: 18px 20px 18px 0;
  }}
  .map-col + .map-col {{
    padding-left: 20px;
    border-left: 1px solid var(--hairline);
  }}
  .map-col.col-skip {{ opacity: 0.78; }}
  .map-col-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 12px;
    margin-bottom: 12px;
    border-bottom: 1px solid var(--hairline);
  }}
  .map-col-title {{
    font-size: 14px;
    font-weight: 600;
    color: var(--ink);
  }}
  .map-items {{
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .map-item-name {{
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 3px;
  }}
  .map-item-role {{
    font-size: 12.5px;
    line-height: 1.55;
    color: var(--ink-2);
    margin-bottom: 6px;
  }}

  /* ── 6. Competitor Comparison Table (Clean Editorial Rules) ── */
  .table-wrap {{
    overflow-x: auto;
    border-top: 1px solid var(--hairline);
    border-bottom: 1px solid var(--hairline);
  }}
  table.comp-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
    min-width: 720px;
  }}
  .comp-table th {{
    text-align: left;
    padding: 12px 14px;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink-muted);
    border-bottom: 1px solid var(--hairline-strong);
    background: var(--surface);
  }}
  .comp-table td {{
    padding: 14px;
    border-bottom: 1px solid var(--hairline);
    vertical-align: top;
    color: var(--ink-2);
    line-height: 1.55;
  }}
  .comp-table tbody tr:last-child td {{ border-bottom: none; }}
  .comp-table tr.highlight-row td {{
    background: var(--accent-soft);
    color: var(--ink);
  }}
  .comp-name {{
    font-weight: 600;
    color: var(--ink);
    font-size: 13.5px;
    margin-bottom: 2px;
  }}
  .comp-tag {{
    font-size: 11.5px;
    color: var(--ink-muted);
  }}

  /* ── 7. 30-Minute Reading Roadmap & Quickstart ── */
  .roadmap-grid {{
    display: grid;
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
    gap: 32px;
    align-items: start;
  }}
  .read-list {{
    border-top: 1px solid var(--hairline);
  }}
  .read-row {{
    display: grid;
    grid-template-columns: 32px minmax(0, 1fr) auto;
    gap: 12px;
    padding: 13px 2px;
    border-bottom: 1px solid var(--hairline);
    align-items: baseline;
  }}
  .read-idx {{
    font-size: 12px;
    font-weight: 600;
    color: var(--accent);
  }}
  .read-files {{
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 3px;
  }}
  .read-desc {{
    font-size: 12.8px;
    line-height: 1.55;
    color: var(--ink-2);
  }}
  .read-time {{
    font-size: 11.5px;
    color: var(--ink-muted);
    white-space: nowrap;
  }}

  .qs-box {{
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 10px;
    padding: 20px;
  }}
  .qs-box h3 {{
    margin: 0 0 8px;
    font-size: 15px;
    font-weight: 600;
    color: var(--ink);
  }}
  .qs-intro {{
    margin: 0 0 6px;
    font-size: 12.8px;
    color: var(--ink-2);
    line-height: 1.55;
  }}
  .qs-box pre {{
    margin: 12px 0;
    padding: 14px 16px;
    background: var(--pre-bg);
    color: var(--pre-fg);
    border: 1px solid var(--hairline);
    border-radius: 7px;
    overflow-x: auto;
    font-family: var(--font-mono);
    font-size: 12px;
    line-height: 1.6;
  }}
  .qs-note {{
    font-size: 12px;
    color: var(--ink-muted);
    line-height: 1.5;
  }}

  .footer-note {{
    margin-top: 64px;
    padding-top: 20px;
    border-top: 1px solid var(--hairline);
    font-size: 12px;
    color: var(--ink-muted);
    text-align: center;
  }}

  @media (max-width: 960px) {{
    .panel-controls {{ flex-wrap: wrap; }}
    .workbench, .split-editorial, .roadmap-grid, .map-grid {{ grid-template-columns: 1fr; }}
    .wb-left {{ border-right: none; border-bottom: 1px solid var(--hairline); }}
    .map-col + .map-col {{ padding-left: 0; border-left: none; border-top: 1px solid var(--hairline); }}
    .example-strip {{ grid-template-columns: 1fr; }}
    .ex-col + .ex-col {{ padding-left: 0; border-left: none; border-top: 1px solid var(--hairline); }}
    .facts-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .gem-cols {{ grid-template-columns: 1fr; }}
  }}
  @media (max-width: 640px) {{
    .nav-links {{ display: none; }}
    .hero h1 {{ font-size: 28px; }}
    .facts-strip {{ grid-template-columns: 1fr; }}
    .gem-detail {{ padding-left: 4px; }}
  }}
</style>
</head>
<body>

<header class="topnav">
  <div class="topnav-inner">
    <a class="brand" href="#overview">
      <span class="brand-mark">{esc(meta.get('badge_letter') or meta['repo_name'][:1].upper())}</span>
      <span>{esc(meta.get('brand_title') or meta['repo_name'])}</span>
    </a>
    <nav class="nav-links" aria-label="Section navigation">
      <a href="#overview">{esc(ui['nav_overview'])}</a>
      <a href="#live-panel">{esc(ui['nav_live'])}</a>
      <a href="#highlights">{esc(ui['nav_highlights'])}</a>
      <a href="#adaptive">{esc(ad['nav_label'])}</a>
      <a href="#repo-map">{esc(ui['nav_map'])}</a>
      <a href="#compare">{esc(ui['nav_compare'])}</a>
      <a href="#roadmap">{esc(ui['nav_roadmap'])}</a>
    </nav>
    <button class="btn" id="btn-theme" type="button">{esc(theme_btn_label)}</button>
  </div>
</header>

<main class="container">
  <!-- 1. 30-Second Overview -->
  <section class="hero" id="overview">
    <div class="hero-meta-row">
      <div class="repo-id-group">
        <span class="repo-slug">{esc(meta['repo_slug'])}{version_tag}</span>
      </div>
      <div class="meta-pills">
{pills_html}
      </div>
    </div>

    <h1>{esc(meta['hero_title'])}</h1>
    <p class="hero-lead">{render_inline_md(meta['hero_lead'])}</p>

    <div class="example-strip">
{chr(10).join(ex_cols)}
    </div>

    <div class="facts-strip">
{facts_html}
    </div>
  </section>

  <!-- 2. Live Architecture Workbench -->
  <section class="editorial-section" id="live-panel">
    <div class="sec-head">
      <div>
        <h2>{esc(lp['title'])}</h2>
        <p>{render_inline_md(lp['subtitle'])}</p>
      </div>
    </div>

    <div class="panel-controls">
      <div class="flow-switch" role="tablist">
{flow_tabs_html}
      </div>
      <div class="ctrl-group">
        <button class="btn" id="btn-prev-step" type="button" aria-label="Previous step">{esc(ui['prev_step'])}</button>
        <button class="btn btn-primary" id="btn-play" type="button">{esc(ui['pause'])}</button>
        <button class="btn" id="btn-next-step" type="button" aria-label="Next step">{esc(ui['next_step'])}</button>
      </div>
    </div>

    <div class="workbench">
      <div class="wb-left">
        <div class="wb-bar">
          <span class="wb-title-mono" id="canvas-title">{esc(first_flow['title'])}</span>
          <span class="live-status" id="status-indicator">
            <span class="live-dot" id="live-dot"></span>
            <span id="live-text">{esc(initial_live_text)}</span>
          </span>
        </div>

        <div class="svg-stage">
          <svg id="live-svg" viewBox="0 0 856 440" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(lp['title'])}"></svg>
        </div>

        <div class="wb-flow-summary">
          <span id="flow-summary-pill">{esc(first_flow['pill'])}</span>
          <span class="mono">{len(first_flow['nodes'])} {esc(ui['canvas_badge_suffix'])}</span>
        </div>

        <div class="inspector-dock" id="inspector-box"></div>
      </div>

      <div class="wb-right">
        <div class="wb-bar">
          <span>{esc(ui['narration_title'])}</span>
          <span class="mono" id="step-counter">{esc(initial_step_text)}</span>
        </div>
        <div class="narr-list" id="narration-list"></div>
      </div>
    </div>
  </section>

  <!-- 3. Top 3 Core Design Highlights -->
  <section class="editorial-section" id="highlights">
    <div class="sec-head">
      <div>
        <h2>{esc(hl['title'])}</h2>
        <p>{render_inline_md(hl['subtitle'])}</p>
      </div>
      <button class="btn" id="btn-toggle-gems" type="button">{esc(ui['expand_all'])}</button>
    </div>

    <div class="accordion">
{chr(10).join(gem_items)}
    </div>
  </section>

  <!-- 4. Mode-Adaptive Section -->
{adaptive_html}

  <!-- 5. Denoised Repo Map -->
  <section class="editorial-section" id="repo-map">
    <div class="sec-head">
      <div>
        <h2>{esc(rm['title'])}</h2>
        <p>{render_inline_md(rm['subtitle'])}</p>
      </div>
    </div>

    <div class="map-grid">
{repo_map_html}
    </div>
  </section>

  <!-- 6. Competitor Comparison -->
  <section class="editorial-section" id="compare">
    <div class="sec-head">
      <div>
        <h2>{esc(comp['title'])}</h2>
        <p>{render_inline_md(comp['subtitle'])}</p>
      </div>
    </div>

    <div class="table-wrap">
      <table class="comp-table">
        <thead>
          <tr>
{comp_heads}
          </tr>
        </thead>
        <tbody>
{chr(10).join(comp_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <!-- 7. 30-Minute Reading Roadmap & Quickstart -->
  <section class="editorial-section" id="roadmap">
    <div class="sec-head">
      <div>
        <h2>{esc(road['title'])}</h2>
        <p>{render_inline_md(road['subtitle'])}</p>
      </div>
    </div>

    <div class="roadmap-grid">
      <div class="read-list">
{chr(10).join(read_steps)}
      </div>

      <div class="qs-box">
        <h3>{esc(qs['title'])}</h3>
{qs_intros}
        <pre>{esc(qs['cmd'])}</pre>
        <div class="qs-note">{render_inline_md(qs['note'])}</div>
      </div>
    </div>
  </section>

  <footer class="footer-note">
    repo-speed-guide ({esc(mode_label)}) · {esc(ui['footer_verified'])} <code>{esc(meta['repo_slug'])}</code>{version_tag} (commit <code>{esc(meta['commit'])}</code>) · {esc(ui['footer_offline'])}
  </footer>
</main>

<script>
(function () {{
  const DATA = {payload_json};
  const FLOWS = DATA.flows;
  const UI = DATA.ui;
  let currentFlowKey = DATA.initialFlow;
  let currentStepIdx = 0;
  let selectedNodeId = FLOWS[currentFlowKey].steps[0].node;
  let isPlaying = true;
  let recordMode = false;
  let timer = null;
  let packetPhase = 0;
  let lastFrame = performance.now();

  const svgEl = document.getElementById("live-svg");
  const narrEl = document.getElementById("narration-list");
  const inspectorEl = document.getElementById("inspector-box");
  const stepCounterEl = document.getElementById("step-counter");
  const canvasTitleEl = document.getElementById("canvas-title");
  const flowPillEl = document.getElementById("flow-summary-pill");
  const btnPlay = document.getElementById("btn-play");
  const liveDot = document.getElementById("live-dot");
  const liveText = document.getElementById("live-text");

  function escHtml(s) {{
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function visualUnits(str) {{
    let w = 0;
    for (const ch of String(str)) {{
      w += ch.charCodeAt(0) > 0x2e7f ? 10.6 : 6.0;
    }}
    return w;
  }}

  function renderStatusChrome() {{
    const flow = FLOWS[currentFlowKey];
    const showLive = recordMode || isPlaying;
    btnPlay.textContent = showLive ? UI.pause : UI.play;
    liveDot.classList.toggle("paused", !showLive);
    const prefix = showLive ? UI.liveRunning : UI.livePaused;
    liveText.textContent = prefix + " · " + (currentStepIdx + 1) + " / " + flow.steps.length;
    stepCounterEl.textContent = UI.stepFmt
      .replace("{{i}}", String(currentStepIdx + 1))
      .replace("{{n}}", String(flow.steps.length));
  }}

  function renderFlowSvg() {{
    const flow = FLOWS[currentFlowKey];
    const step = flow.steps[currentStepIdx];
    canvasTitleEl.textContent = flow.title;
    flowPillEl.textContent = flow.pill;

    const defs = `
      <defs>
        <marker id="arr-idle" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
          <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="var(--wire)" />
        </marker>
        <marker id="arr-active" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.2" markerHeight="6.2" orient="auto-start-reverse">
          <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="var(--accent)" />
        </marker>
      </defs>`;

    const edgesMarkup = flow.edges.map((e) => {{
      const isActive = step.edge === e.id;
      const stroke = isActive ? "var(--accent)" : "var(--wire)";
      const width = isActive ? 2.2 : 1.3;
      const dash = e.dashed ? 'stroke-dasharray="4 4"' : "";
      const marker = isActive ? "url(#arr-active)" : "url(#arr-idle)";
      return `<path id="edge-${{escHtml(e.id)}}" d="${{escHtml(e.path)}}" fill="none" stroke="${{stroke}}" stroke-width="${{width}}" ${{dash}} marker-end="${{marker}}" />`;
    }}).join("");

    const nodesMarkup = flow.nodes.map((n) => {{
      const isStepActive = step.node === n.id;
      const isSelected = selectedNodeId === n.id;
      const stroke = isStepActive ? "var(--accent)" : (isSelected ? "var(--ink-muted)" : "var(--hairline-strong)");
      const strokeW = isStepActive ? 1.8 : 1.1;
      const fill = isStepActive ? "var(--node-active-bg)" : "var(--node-bg)";
      const ring = isStepActive
        ? `<rect x="${{n.x - 3.5}}" y="${{n.y - 3.5}}" width="${{n.w + 7}}" height="${{n.h + 7}}" rx="11" fill="none" stroke="var(--accent-ring)" stroke-width="1.3" />`
        : "";
      return `
        <g class="node-group" data-node="${{escHtml(n.id)}}" tabindex="0" role="button" aria-label="${{escHtml(n.title)}}">
          ${{ring}}
          <rect class="node-box" x="${{n.x}}" y="${{n.y}}" width="${{n.w}}" height="${{n.h}}" rx="8" fill="${{fill}}" stroke="${{stroke}}" stroke-width="${{strokeW}}" />
          <text x="${{n.x + 14}}" y="${{n.y + 31}}" fill="var(--ink)" font-size="13.5" font-weight="600" font-family="var(--font-body)">${{escHtml(n.title)}}</text>
          <text x="${{n.x + 14}}" y="${{n.y + 53}}" fill="var(--ink-muted)" font-size="11" font-family="var(--font-body)">${{escHtml(n.sub)}}</text>
        </g>`;
    }}).join("");

    const labelsMarkup = flow.edges.map((e) => {{
      const isActive = step.edge === e.id;
      const w = Math.max(52, Math.round(visualUnits(e.label) + 16));
      const h = 20;
      return `
        <g>
          <rect x="${{e.lx - w / 2}}" y="${{e.ly - h / 2}}" width="${{w}}" height="${{h}}" rx="5"
            fill="${{isActive ? "var(--accent)" : "var(--surface)"}}"
            stroke="${{isActive ? "var(--accent)" : "var(--hairline)"}}" stroke-width="1" />
          <text x="${{e.lx}}" y="${{e.ly + 3.5}}" text-anchor="middle"
            fill="${{isActive ? "#faf9f5" : "var(--ink-muted)"}}" font-size="10" font-weight="600" font-family="var(--font-body)">${{escHtml(e.label)}}</text>
        </g>`;
    }}).join("");

    const ambientDots = flow.edges.map((e) =>
      `<circle class="ambient-dot" data-edge="${{escHtml(e.id)}}" r="2.6" fill="var(--wire)" opacity="0.55" />`
    ).join("");

    const packetMarkup = `
      ${{ambientDots}}
      <circle id="packet-trail" r="7.5" fill="var(--accent)" opacity="0.20" />
      <circle id="packet-dot" r="4.5" fill="var(--accent)" />
    `;

    svgEl.innerHTML = defs + edgesMarkup + packetMarkup + nodesMarkup + labelsMarkup;

    svgEl.querySelectorAll(".node-group").forEach((g) => {{
      g.addEventListener("click", () => {{
        selectedNodeId = g.getAttribute("data-node");
        const stepIdx = flow.steps.findIndex((s) => s.node === selectedNodeId);
        if (stepIdx >= 0) currentStepIdx = stepIdx;
        renderAllPanel();
      }});
    }});

    updatePacketPosition();
  }}

  function updatePacketPosition() {{
    const flow = FLOWS[currentFlowKey];
    const step = flow.steps[currentStepIdx];
    const pathEl = svgEl.querySelector("#edge-" + CSS.escape(step.edge));
    const dot = svgEl.querySelector("#packet-dot");
    const trail = svgEl.querySelector("#packet-trail");
    if (pathEl && dot && trail) {{
      const len = pathEl.getTotalLength();
      const p1 = pathEl.getPointAtLength(len * packetPhase);
      dot.setAttribute("cx", p1.x.toFixed(1));
      dot.setAttribute("cy", p1.y.toFixed(1));
      trail.setAttribute("cx", p1.x.toFixed(1));
      trail.setAttribute("cy", p1.y.toFixed(1));
    }}
    svgEl.querySelectorAll(".ambient-dot").forEach((ad, idx) => {{
      const eid = ad.getAttribute("data-edge");
      if (eid === step.edge) {{
        ad.setAttribute("opacity", "0");
        return;
      }}
      const ep = svgEl.querySelector("#edge-" + CSS.escape(eid));
      if (!ep) return;
      const len = ep.getTotalLength();
      const ph = (packetPhase * 0.72 + idx * 0.21) % 1;
      const pt = ep.getPointAtLength(len * ph);
      ad.setAttribute("cx", pt.x.toFixed(1));
      ad.setAttribute("cy", pt.y.toFixed(1));
      ad.setAttribute("opacity", "0.48");
    }});
  }}

  function renderNarration() {{
    const flow = FLOWS[currentFlowKey];
    narrEl.innerHTML = flow.steps.map((s, idx) => `
      <div class="narr-item ${{idx === currentStepIdx ? "active" : ""}}" data-idx="${{idx}}">
        <div class="narr-top">
          <span class="narr-step-tag">${{escHtml(s.tag)}}</span>
          <span class="narr-file mono">${{escHtml(s.file)}}</span>
        </div>
        <div class="narr-title">${{escHtml(s.title)}}</div>
        <div class="narr-desc">${{escHtml(s.desc)}}</div>
      </div>`).join("");

    narrEl.querySelectorAll(".narr-item").forEach((el) => {{
      el.addEventListener("click", () => {{
        currentStepIdx = Number(el.getAttribute("data-idx"));
        selectedNodeId = flow.steps[currentStepIdx].node;
        packetPhase = 0;
        renderAllPanel();
      }});
    }});
  }}

  function renderInspector() {{
    const flow = FLOWS[currentFlowKey];
    const node = flow.nodes.find((n) => n.id === selectedNodeId) || flow.nodes[0];
    inspectorEl.innerHTML = `
      <div class="insp-head">
        <span class="insp-title">${{escHtml(node.title)}}</span>
        <span class="insp-sub">${{escHtml(node.sub)}}</span>
      </div>
      <p class="insp-role">${{escHtml(node.role)}}</p>
      <div class="file-chips">
        ${{node.files.map((f) => `<span class="file-chip mono">${{escHtml(f)}}</span>`).join("")}}
      </div>`;
  }}

  function renderAllPanel() {{
    renderStatusChrome();
    renderFlowSvg();
    renderNarration();
    renderInspector();
  }}

  function startLoop() {{
    if (timer) clearInterval(timer);
    timer = setInterval(() => {{
      if (!isPlaying || recordMode) return;
      const flow = FLOWS[currentFlowKey];
      currentStepIdx = (currentStepIdx + 1) % flow.steps.length;
      selectedNodeId = flow.steps[currentStepIdx].node;
      packetPhase = 0;
      renderAllPanel();
    }}, 3400);
  }}

  function tickPacket(now) {{
    const dt = Math.min((now - lastFrame) / 1000, 0.08);
    lastFrame = now;
    if (isPlaying && !recordMode) {{
      packetPhase = (packetPhase + dt * 0.55) % 1;
      updatePacketPosition();
    }}
    requestAnimationFrame(tickPacket);
  }}

  // Deterministic capture hook for record_webp.py — keeps live running chrome intact!
  window.__setFrame = function (stepIdx, phase) {{
    recordMode = true;
    const flow = FLOWS[currentFlowKey];
    currentStepIdx = ((Number(stepIdx) % flow.steps.length) + flow.steps.length) % flow.steps.length;
    selectedNodeId = flow.steps[currentStepIdx].node;
    packetPhase = Math.max(0, Math.min(1, Number(phase) || 0));
    renderAllPanel();
  }};

  document.querySelectorAll(".flow-btn").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll(".flow-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentFlowKey = btn.getAttribute("data-flow");
      currentStepIdx = 0;
      selectedNodeId = FLOWS[currentFlowKey].steps[0].node;
      packetPhase = 0;
      renderAllPanel();
    }});
  }});

  btnPlay.addEventListener("click", () => {{
    recordMode = false;
    isPlaying = !isPlaying;
    renderStatusChrome();
  }});

  document.getElementById("btn-prev-step").addEventListener("click", () => {{
    const flow = FLOWS[currentFlowKey];
    currentStepIdx = (currentStepIdx - 1 + flow.steps.length) % flow.steps.length;
    selectedNodeId = flow.steps[currentStepIdx].node;
    packetPhase = 0;
    renderAllPanel();
  }});

  document.getElementById("btn-next-step").addEventListener("click", () => {{
    const flow = FLOWS[currentFlowKey];
    currentStepIdx = (currentStepIdx + 1) % flow.steps.length;
    selectedNodeId = flow.steps[currentStepIdx].node;
    packetPhase = 0;
    renderAllPanel();
  }});

  if (DATA.adaptive.kind === "learning") {{
    const renderMetrics = (key) => {{
      const rows = DATA.adaptive.metrics[key] || [];
      const barsEl = document.getElementById("metric-bars");
      if (!barsEl) return;
      barsEl.innerHTML = rows.map((r) => `
        <div class="bar-row">
          <div class="bar-meta">
            <span>${{escHtml(r.label)}}</span>
            <span class="mono" style="color:${{escHtml(r.color)}};">${{escHtml(r.text)}}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${{Math.min(100, Math.max(0, Number(r.val) || 0))}}%;background:${{escHtml(r.color)}};"></div>
          </div>
        </div>`).join("");
    }};
    document.querySelectorAll("#metric-tabs .seg-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll("#metric-tabs .seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        renderMetrics(btn.getAttribute("data-metric"));
      }});
    }});
    renderMetrics(DATA.adaptive.defaultTab);
  }} else {{
    document.querySelectorAll(".journey-row").forEach((row) => {{
      row.addEventListener("click", () => {{
        document.querySelectorAll(".journey-row").forEach((r) => r.classList.remove("active"));
        row.classList.add("active");
      }});
    }});
    const renderBoundaries = (key) => {{
      const items = DATA.adaptive.boundaries[key] || [];
      const listEl = document.getElementById("bound-list");
      if (!listEl) return;
      listEl.innerHTML = items.map((it) => `
        <div class="bound-item">
          <div class="bound-item-head">
            <span class="bound-item-title">${{escHtml(it.title)}}</span>
            <span class="tag ${{escHtml(it.badgeClass)}}">${{escHtml(it.badge)}}</span>
          </div>
          <div class="bound-item-desc">${{escHtml(it.desc)}}</div>
        </div>`).join("");
    }};
    document.querySelectorAll("#bound-tabs .seg-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll("#bound-tabs .seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        renderBoundaries(btn.getAttribute("data-bound"));
      }});
    }});
    renderBoundaries(DATA.adaptive.defaultTab);
  }}

  const btnGems = document.getElementById("btn-toggle-gems");
  btnGems.addEventListener("click", () => {{
    const cards = Array.from(document.querySelectorAll("details.gem-card"));
    const allOpen = cards.every((c) => c.open);
    cards.forEach((c) => {{ c.open = !allOpen; }});
    btnGems.textContent = allOpen ? UI.expandAll : UI.collapseAll;
  }});

  const btnTheme = document.getElementById("btn-theme");
  btnTheme.addEventListener("click", () => {{
    const cur = document.documentElement.getAttribute("data-theme") || "light";
    const next = cur === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    btnTheme.textContent = next === "light" ? UI.themeToDark : UI.themeToLight;
  }});

  renderAllPanel();
  startLoop();
  requestAnimationFrame(tickPacket);
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a validated repo-speed-guide JSON into offline HTML.")
    parser.add_argument("--input", "-i", required=True, type=Path, help="Path to guide JSON")
    parser.add_argument("--out", "-o", required=True, type=Path, help="Path to output HTML file")
    args = parser.parse_args()

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: Failed to parse JSON {args.input}: {exc}", file=sys.stderr)
        return 1

    output_html = render_html(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output_html, encoding="utf-8")
    print(f"RENDERED: {args.out} ({len(output_html.encode('utf-8')):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
