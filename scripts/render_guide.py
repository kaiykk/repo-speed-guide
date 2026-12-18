#!/usr/bin/env python3
"""Deterministic single-file offline HTML renderer for repo-speed-guide.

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
    "top-left": {"x": 24, "y": 38, "w": 196, "h": 80},
    "top-mid": {"x": 312, "y": 38, "w": 196, "h": 80},
    "top-right": {"x": 600, "y": 38, "w": 196, "h": 80},
    "mid-right": {"x": 600, "y": 210, "w": 196, "h": 80},
    "mid-mid": {"x": 312, "y": 210, "w": 196, "h": 80},
    "mid-left": {"x": 24, "y": 210, "w": 196, "h": 80},
    "bottom-wide": {"x": 24, "y": 364, "w": 772, "h": 74},
}

DEFAULT_SLOT_ORDERS: dict[int, list[str]] = {
    4: ["top-left", "top-right", "mid-right", "bottom-wide"],
    5: ["top-left", "top-mid", "top-right", "mid-mid", "bottom-wide"],
    6: ["top-left", "top-mid", "top-right", "mid-right", "mid-mid", "bottom-wide"],
}

TONE_TO_PILL = {
    "blue": "pill-blue",
    "green": "pill-green",
    "amber": "pill-amber",
    "purple": "pill-purple",
    "red": "pill-red",
    "neutral": "pill-neutral",
}

TONE_TO_BADGE = {
    "blue": "st-blue",
    "green": "st-green",
    "amber": "st-amber",
    "purple": "st-purple",
    "red": "st-red",
    "neutral": "st-neutral",
}

TONE_TO_COLOR_VAR = {
    "blue": "var(--acc1)",
    "green": "var(--acc2)",
    "amber": "var(--acc3)",
    "purple": "var(--acc4)",
    "red": "var(--acc5)",
    "neutral": "var(--fg-subtle)",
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
        "theme_to_dark": "切换暗色面板",
        "theme_to_light": "切换浅色信息图",
        "prev_step": "← 上一步",
        "next_step": "下一步 →",
        "pause": "⏸ 暂停动画",
        "play": "▶ 继续运转",
        "live_running": "实时模拟运转中",
        "live_paused": "已暂停（可手动单步）",
        "canvas_hint": "💡 点击画布中任意模块方框，可在右侧底部查看对应职责与仓库真实路径",
        "canvas_badge_suffix": "模块全景 · 零代码墙",
        "narration_title": "实时运行旁白（白话同步）",
        "step_fmt": "第 {i} / {n} 步",
        "inspector_label": "📌 当前聚焦模块详情",
        "expand_all": "全部展开",
        "collapse_all": "全部收起",
        "toggle_open": " 收起",
        "toggle_closed": " 展开深挖",
        "source_prefix": "关键源码入口：",
        "doc_prefix": "关联文档：",
        "mode_learning": "学习 / 演进型模板",
        "mode_product": "产品 / 工具型模板",
        "footer_verified": "全部数据与源码路径核对自",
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
        "theme_to_dark": "Dark Panel",
        "theme_to_light": "Light Infographic",
        "prev_step": "← Prev",
        "next_step": "Next →",
        "pause": "⏸ Pause",
        "play": "▶ Resume",
        "live_running": "Simulating live",
        "live_paused": "Paused (step manually)",
        "canvas_hint": "Click any module box to inspect its role and real source files below",
        "canvas_badge_suffix": "modules · zero code walls",
        "narration_title": "Live Narration (Plain English)",
        "step_fmt": "Step {i} / {n}",
        "inspector_label": "Selected Module Details",
        "expand_all": "Expand All",
        "collapse_all": "Collapse All",
        "toggle_open": " Collapse",
        "toggle_closed": " Deep Dive",
        "source_prefix": "Key source files: ",
        "doc_prefix": "Docs: ",
        "mode_learning": "Learning / Evolution Mode",
        "mode_product": "Product / Tool Mode",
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
            return f"M {x1} {y1} L {x2} {y2}", (x1 + x2) // 2, y1 - 18
        else:
            x1, y1 = sx, scy
            x2, y2 = dx + dw, dcy
            return f"M {x1} {y1} L {x2} {y2}", (x1 + x2) // 2, y1 - 18

    if dw >= 500 and sy < dy:
        if 260 <= scx <= 560:
            x = scx
            y1, y2 = sy + sh, dy
            return f"M {x} {y1} L {x} {y2}", x, (y1 + y2) // 2
        if sy < 150 and sx >= 500:
            y_start = scy
            lane_x = sx + sw + 14
            mid_y = dy - 34
            x2 = min(dx + dw - 180, sx + sw - 160)
            return (
                f"M {sx + sw} {y_start} L {lane_x} {y_start} L {lane_x} {mid_y} L {x2} {mid_y} L {x2} {dy}",
                (lane_x + x2) // 2 - 20,
                mid_y,
            )
        x1 = sx + sw - 34
        y1 = sy + sh
        mid_y = dy - 36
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
            badge_cls = TONE_TO_BADGE.get(st.get("tone", "blue"), "st-blue")
            stages_html.append(
                f"""        <div class="stage-row{deferred_cls}">
          <span class="stage-badge {badge_cls}">{esc(st['badge'])}</span>
          <div>
            <div class="stage-name">{render_inline_md(st['name'])}</div>
            <div class="stage-desc">{render_inline_md(st['desc'])}</div>
          </div>
        </div>"""
            )

        tabs_html = []
        metrics_payload: dict[str, list[dict[str, Any]]] = {}
        for idx, tab in enumerate(ad["metric_tabs"]):
            active = " active" if idx == 0 else ""
            tabs_html.append(
                f'          <button class="metric-tab{active}" data-metric="{esc(tab["id"])}" type="button">{esc(tab["label"])}</button>'
            )
            metrics_payload[tab["id"]] = [
                {
                    "label": b["label"],
                    "val": b["value"],
                    "text": b["text"],
                    "color": TONE_TO_COLOR_VAR.get(b.get("tone", "blue"), "var(--acc1)"),
                }
                for b in tab["bars"]
            ]

        insights_html = [
            f'          <div class="insight-item"><strong>{esc(ins["lead"])}</strong>{render_inline_md(ins["body"])}</div>'
            for ins in ad.get("insights", [])
        ]

        section_html = f"""  <section class="section" id="adaptive">
    <div class="section-head">
      <div>
        <div class="section-kicker">{esc(ad['kicker'])}</div>
        <h2 class="section-title">{esc(ad['title'])}</h2>
        <p class="section-sub">{render_inline_md(ad['subtitle'])}</p>
      </div>
    </div>

    <div class="evo-results-grid">
      <div class="timeline">
{chr(10).join(stages_html)}
      </div>

      <div class="chart-card">
        <div>
          <div style="font-size:14.5px;font-weight:800;margin-bottom:4px;">{esc(ad.get('metrics_title', 'Key Metrics'))}</div>
          <div style="font-size:12px;color:var(--fg-muted);">{render_inline_md(ad.get('metrics_note', ''))}</div>
        </div>

        <div class="metric-tabs" id="metric-tabs">
{chr(10).join(tabs_html)}
        </div>

        <div class="bars" id="metric-bars"></div>

        <div class="insight-list">
{chr(10).join(insights_html)}
        </div>
      </div>
    </div>
  </section>"""
        return section_html, {"kind": "learning", "defaultTab": ad["metric_tabs"][0]["id"], "metrics": metrics_payload}

    journey_html = []
    for idx, step in enumerate(ad["journey"]):
        active = " active" if idx == 0 else ""
        badge_cls = TONE_TO_BADGE.get(step.get("tone", "blue"), "st-blue")
        chips = step.get("chips") or []
        chips_markup = "".join(f'<span class="journey-chip">{render_inline_md(c)}</span>' for c in chips)
        meta_block = f'\n            <div class="journey-meta">{chips_markup}</div>' if chips_markup else ""
        journey_html.append(
            f"""        <div class="journey-row{active}" data-step="{idx}">
          <span class="stage-badge {badge_cls}">{esc(step['badge'])}</span>
          <div>
            <div class="stage-name">{render_inline_md(step['name'])}</div>
            <div class="stage-desc">{render_inline_md(step['desc'])}</div>{meta_block}
          </div>
        </div>"""
        )

    btabs_html = []
    boundaries_payload: dict[str, list[dict[str, Any]]] = {}
    for idx, tab in enumerate(ad["boundary_tabs"]):
        active = " active" if idx == 0 else ""
        btabs_html.append(
            f'          <button class="bound-tab{active}" data-bound="{esc(tab["id"])}" type="button">{esc(tab["label"])}</button>'
        )
        boundaries_payload[tab["id"]] = [
            {
                "title": it["title"],
                "badge": it["badge"],
                "badgeClass": TONE_TO_PILL.get(it.get("badge_tone", "neutral"), "pill-neutral"),
                "desc": it["desc"],
            }
            for it in tab["items"]
        ]

    section_html = f"""  <section class="section" id="adaptive">
    <div class="section-head">
      <div>
        <div class="section-kicker">{esc(ad['kicker'])}</div>
        <h2 class="section-title">{esc(ad['title'])}</h2>
        <p class="section-sub">{render_inline_md(ad['subtitle'])}</p>
      </div>
    </div>

    <div class="product-grid">
      <div class="journey-list" id="journey-list">
{chr(10).join(journey_html)}
      </div>

      <div class="boundary-card">
        <div>
          <div style="font-size:14.5px;font-weight:800;margin-bottom:4px;">{esc(ad.get('boundaries_title', 'Dependencies & Boundaries'))}</div>
          <div style="font-size:12px;color:var(--fg-muted);">{render_inline_md(ad.get('boundaries_note', ''))}</div>
        </div>

        <div class="bound-tabs" id="bound-tabs">
{chr(10).join(btabs_html)}
        </div>

        <div class="bound-list" id="bound-list"></div>
      </div>
    </div>
  </section>"""
    return section_html, {"kind": "product", "defaultTab": ad["boundary_tabs"][0]["id"], "boundaries": boundaries_payload}


def render_map_column(col: dict[str, Any], col_cls: str, pill_cls: str) -> str:
    mods = []
    for item in col["items"]:
        files = item.get("files") or []
        chips_html = ""
        if files:
            chips = "".join(f'<span class="file-chip mono">{esc(f)}</span>' for f in files)
            chips_html = f'\n          <div class="file-chips">{chips}</div>'
        mods.append(
            f"""        <div class="mod-item">
          <div class="mod-name">{render_inline_md(item['name'])}</div>
          <div class="mod-role">{render_inline_md(item['role'])}</div>{chips_html}
        </div>"""
        )
    return f"""      <div class="layer-col {col_cls}">
        <div class="layer-title">
          <span>{esc(col['title'])}</span>
          <span class="pill {pill_cls}" style="margin:0;">{esc(col['badge'])}</span>
        </div>
{chr(10).join(mods)}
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
        f'      <span class="pill {TONE_TO_PILL.get(p["tone"], "pill-neutral")}">{esc(p["text"])}</span>'
        for p in meta["pills"]
    )

    ex = data["example"]
    ex_parts = []
    for idx, st in enumerate(ex["steps"]):
        if idx > 0:
            ex_parts.append('        <div class="ex-arrow">→</div>')
        ex_parts.append(
            f"""        <div class="ex-step">
          <div class="ex-step-title">{esc(st['title'])}</div>
          {render_inline_md(st['body'])}
        </div>"""
        )

    facts_html = "\n".join(
        f"""      <div class="fact-card">
        <div class="fact-k">{esc(f['k'])}</div>
        <div class="fact-v">{esc(f['v'])}</div>
        <div class="fact-d">{render_inline_md(f['d'])}</div>
      </div>"""
        for f in data["quick_facts"]
    )

    lp = data["live_panel"]
    resolved_flows = [resolve_flow_geometry(f) for f in lp["flows"]]
    flows_by_id = {f["id"]: f for f in resolved_flows}
    first_flow = resolved_flows[0]
    flow_tabs_html = "\n".join(
        f'        <button class="seg-tab{" active" if idx == 0 else ""}" data-flow="{esc(f["id"])}" type="button">{esc(f["tab_label"])}</button>'
        for idx, f in enumerate(resolved_flows)
    )

    hl = data["highlights"]
    gem_cards = []
    num_classes = ["gem-num-1", "gem-num-2", "gem-num-3"]
    for idx, item in enumerate(hl["items"]):
        src_chips = " · ".join(f"<code>{esc(p)}</code>" for p in item["source_files"])
        doc_refs = item.get("doc_refs") or []
        doc_span = (
            f'<span>{esc(ui["doc_prefix"])}{" · ".join(f"<code>{esc(p)}</code>" for p in doc_refs)}</span>'
            if doc_refs
            else ""
        )
        gem_cards.append(
            f"""      <details class="gem-card">
        <summary>
          <span class="gem-num {num_classes[idx]}">0{idx + 1}</span>
          <div>
            <h3 class="gem-title">{esc(item['title'])}</h3>
            <p class="gem-oneliner">{render_inline_md(item['oneliner'])}</p>
          </div>
          <span class="gem-toggle"></span>
        </summary>
        <div class="gem-detail">
          <div class="gem-subcard">
            <h4>{esc(item['why_title'])}</h4>
            <p>{render_inline_md(item['why_body'])}</p>
          </div>
          <div class="gem-subcard">
            <h4>{esc(item['copy_title'])}</h4>
            <p>{render_inline_md(item['copy_body'])}</p>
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
            render_map_column(rm["core"], "core", "pill-blue"),
            render_map_column(rm["ext"], "ext", "pill-amber"),
            render_map_column(rm["skip"], "skip", "pill-neutral"),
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
            f"""        <div class="read-step">
          <span class="read-idx">{idx + 1}</span>
          <div>
            <div style="font-size:13.5px;font-weight:700;">{files_inline}{extra}</div>
            <div style="font-size:12.5px;color:var(--fg-muted);">{render_inline_md(st['desc'])}</div>
          </div>
          <span class="read-time">{esc(st['time'])}</span>
        </div>"""
        )

    qs = road["quickstart"]
    qs_intros = "\n".join(
        f'        <div style="font-size:12.5px;color:var(--fg-muted);">{render_inline_md(line)}</div>'
        for line in qs["intros"]
    )

    mode_label = ui["mode_learning"] if mode == "learning" else ui["mode_product"]
    version_tag = f" · {esc(meta['version'])}" if meta.get("version") else ""
    accent_grad = (
        "linear-gradient(135deg, var(--acc1), var(--acc4))"
        if mode == "learning"
        else "linear-gradient(135deg, var(--acc2), var(--acc1))"
    )
    hero_rad_a = "var(--acc1-soft)" if mode == "learning" else "var(--acc2-soft)"
    hero_rad_b = "var(--acc2-soft)" if mode == "learning" else "var(--acc1-soft)"
    initial_step_text = ui["step_fmt"].format(i=1, n=len(first_flow["steps"]))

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
    --bg: #f6f7fb;
    --bg-elev: #ffffff;
    --bg-soft: #eef1f8;
    --bg-panel: #f9fafd;
    --border: #dfe4ee;
    --border-strong: #c8d1e2;
    --fg: #151c2c;
    --fg-muted: #52607a;
    --fg-subtle: #7a879e;
    --acc1: #2563eb;
    --acc1-soft: #eaf1ff;
    --acc2: #0f9d7a;
    --acc2-soft: #e6f7f2;
    --acc3: #d97706;
    --acc3-soft: #fef4e6;
    --acc4: #7c3aed;
    --acc4-soft: #f2ebff;
    --acc5: #dc2626;
    --acc5-soft: #feeceb;
    --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
    --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.07);
    --canvas-bg: #fcfdff;
    --canvas-grid: rgba(37, 99, 235, 0.06);
    --wire: #b9c5dc;
    --code-bg: #eef2f9;
  }}

  [data-theme="dark"] {{
    --bg: #0b101b;
    --bg-elev: #111827;
    --bg-soft: #172133;
    --bg-panel: #0f1624;
    --border: #233149;
    --border-strong: #324464;
    --fg: #eef3fb;
    --fg-muted: #9eb0cc;
    --fg-subtle: #6f82a3;
    --acc1: #60a5fa;
    --acc1-soft: rgba(96, 165, 250, 0.14);
    --acc2: #34d399;
    --acc2-soft: rgba(52, 211, 153, 0.14);
    --acc3: #fbbf24;
    --acc3-soft: rgba(251, 191, 36, 0.14);
    --acc4: #a78bfa;
    --acc4-soft: rgba(167, 139, 250, 0.15);
    --acc5: #f87171;
    --acc5-soft: rgba(248, 113, 113, 0.15);
    --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.35);
    --shadow-md: 0 12px 30px rgba(0, 0, 0, 0.45);
    --canvas-bg: #0a0f1a;
    --canvas-grid: rgba(96, 165, 250, 0.07);
    --wire: #304463;
    --code-bg: #172236;
  }}

  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--fg);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", Roboto, sans-serif;
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
  }}
  code, pre, .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  a {{ color: var(--acc1); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  .topnav {{
    position: sticky;
    top: 0;
    z-index: 40;
    backdrop-filter: blur(12px);
    background: color-mix(in srgb, var(--bg-elev) 88%, transparent);
    border-bottom: 1px solid var(--border);
  }}
  .topnav-inner {{
    max-width: 1180px;
    margin: 0 auto;
    padding: 10px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }}
  .brand-badge {{
    width: 28px;
    height: 28px;
    border-radius: 8px;
    background: {accent_grad};
    color: #fff;
    display: grid;
    place-items: center;
    font-size: 14px;
    font-weight: 800;
  }}
  .nav-links {{ display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }}
  .nav-links a {{ color: var(--fg-muted); font-size: 13px; padding: 5px 10px; border-radius: 7px; font-weight: 500; }}
  .nav-links a:hover {{ background: var(--bg-soft); color: var(--fg); text-decoration: none; }}
  .nav-actions {{ display: flex; align-items: center; gap: 8px; }}
  .btn {{
    border: 1px solid var(--border);
    background: var(--bg-elev);
    color: var(--fg);
    padding: 6px 12px;
    border-radius: 8px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.15s ease;
  }}
  .btn:hover {{ border-color: var(--acc1); color: var(--acc1); }}
  .btn-primary {{ background: var(--acc1); border-color: var(--acc1); color: #fff; }}
  .btn-primary:hover {{ filter: brightness(1.06); color: #fff; }}

  .container {{ max-width: 1180px; margin: 0 auto; padding: 28px 24px 72px; display: flex; flex-direction: column; gap: 32px; }}
  .section {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 18px; padding: 26px 28px; box-shadow: var(--shadow-sm); }}
  .section-head {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 18px; flex-wrap: wrap; }}
  .section-kicker {{ font-size: 12px; font-weight: 700; letter-spacing: 0.04em; color: var(--acc1); text-transform: uppercase; margin-bottom: 4px; }}
  .section-title {{ margin: 0; font-size: 21px; font-weight: 800; letter-spacing: -0.02em; }}
  .section-sub {{ margin: 4px 0 0; color: var(--fg-muted); font-size: 13.5px; }}

  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
  .pill {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; border: 1px solid transparent; }}
  .pill-blue {{ background: var(--acc1-soft); color: var(--acc1); }}
  .pill-green {{ background: var(--acc2-soft); color: var(--acc2); }}
  .pill-amber {{ background: var(--acc3-soft); color: var(--acc3); }}
  .pill-purple {{ background: var(--acc4-soft); color: var(--acc4); }}
  .pill-red {{ background: var(--acc5-soft); color: var(--acc5); }}
  .pill-neutral {{ background: var(--bg-soft); color: var(--fg-muted); border-color: var(--border); }}

  .hero {{
    background:
      radial-gradient(900px 260px at 90% -10%, {hero_rad_a}, transparent 60%),
      radial-gradient(650px 240px at 8% 110%, {hero_rad_b}, transparent 60%),
      var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 30px 32px;
    box-shadow: var(--shadow-md);
  }}
  .hero h1 {{ margin: 0 0 10px; font-size: 28px; line-height: 1.28; font-weight: 800; letter-spacing: -0.025em; }}
  .hero-lead {{ font-size: 16px; color: var(--fg-muted); max-width: 940px; margin: 0 0 22px; }}
  .hero-lead strong {{ color: var(--fg); }}

  .example-box {{ background: var(--bg-panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; margin-bottom: 20px; }}
  .example-label {{ font-size: 12px; font-weight: 700; color: var(--acc2); margin-bottom: 10px; display: flex; align-items: center; gap: 6px; }}
  .example-flow {{ display: grid; grid-template-columns: 1fr auto 1.25fr auto 1.15fr; gap: 12px; align-items: center; }}
  .ex-step {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; font-size: 13px; }}
  .ex-step-title {{ font-size: 11.5px; font-weight: 700; color: var(--fg-subtle); margin-bottom: 4px; }}
  .ex-arrow {{ color: var(--acc1); font-weight: 800; font-size: 18px; text-align: center; }}

  .fact-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .fact-card {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px; }}
  .fact-k {{ font-size: 12px; color: var(--fg-subtle); font-weight: 600; margin-bottom: 4px; }}
  .fact-v {{ font-size: 14px; font-weight: 700; color: var(--fg); margin-bottom: 4px; }}
  .fact-d {{ font-size: 12.5px; color: var(--fg-muted); line-height: 1.5; }}

  .panel-toolbar {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }}
  .seg-tabs {{ display: inline-flex; background: var(--bg-soft); border: 1px solid var(--border); border-radius: 10px; padding: 3px; gap: 4px; flex-wrap: wrap; }}
  .seg-tab {{ border: none; background: transparent; color: var(--fg-muted); padding: 7px 14px; border-radius: 7px; font-size: 13px; font-weight: 600; cursor: pointer; transition: all 0.15s; }}
  .seg-tab.active {{ background: var(--bg-elev); color: var(--fg); box-shadow: var(--shadow-sm); }}
  .panel-controls {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .live-grid {{ display: grid; grid-template-columns: minmax(0, 1.52fr) minmax(320px, 0.98fr); gap: 16px; align-items: start; }}
  .canvas-frame {{
    background: radial-gradient(circle at 1px 1px, var(--canvas-grid) 1px, transparent 0) 0 0 / 20px 20px, var(--canvas-bg);
    border: 1px solid var(--border);
    border-radius: 14px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .canvas-bar {{ display: flex; align-items: center; justify-content: space-between; padding: 9px 14px; border-bottom: 1px solid var(--border); background: var(--bg-panel); font-size: 12px; color: var(--fg-muted); }}
  .canvas-dots {{ display: flex; align-items: center; gap: 6px; }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; }}
  .dot-r {{ background: #f87171; }}
  .dot-y {{ background: #fbbf24; }}
  .dot-g {{ background: #34d399; }}
  .status-live {{ display: inline-flex; align-items: center; gap: 6px; font-weight: 600; color: var(--acc2); }}
  .pulse {{ width: 8px; height: 8px; border-radius: 50%; background: var(--acc2); animation: pulse-ring 1.6s infinite; }}
  @keyframes pulse-ring {{
    0% {{ box-shadow: 0 0 0 0 color-mix(in srgb, var(--acc2) 55%, transparent); }}
    70% {{ box-shadow: 0 0 0 7px transparent; }}
    100% {{ box-shadow: 0 0 0 0 transparent; }}
  }}
  .svg-wrap {{ padding: 12px 14px; display: flex; align-items: center; justify-content: center; }}
  svg#live-svg {{ width: 100%; height: auto; display: block; user-select: none; }}
  .node-group {{ cursor: pointer; }}
  .node-box {{ transition: stroke 0.2s ease, stroke-width 0.2s ease; }}
  .node-group:hover .node-box {{ stroke: var(--acc1); stroke-width: 2.2; }}
  .canvas-hint {{ padding: 8px 14px; border-top: 1px solid var(--border); background: var(--bg-panel); font-size: 12px; color: var(--fg-subtle); display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}

  .side-panel {{ background: var(--bg-panel); border: 1px solid var(--border); border-radius: 14px; display: flex; flex-direction: column; overflow: hidden; }}
  .side-head {{ padding: 10px 14px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 700; }}
  .step-counter {{ font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: var(--acc1-soft); color: var(--acc1); }}
  .narration-list {{ padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; }}
  .narr-item {{ border: 1px solid var(--border); background: var(--bg-elev); border-radius: 9px; padding: 8px 11px; cursor: pointer; transition: all 0.2s ease; opacity: 0.72; }}
  .narr-item:hover {{ opacity: 0.96; border-color: var(--border-strong); }}
  .narr-item.active {{ opacity: 1; border-color: var(--acc1); background: color-mix(in srgb, var(--acc1-soft) 55%, var(--bg-elev)); box-shadow: 0 3px 12px color-mix(in srgb, var(--acc1) 14%, transparent); padding: 10px 12px; }}
  .narr-top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 2px; }}
  .narr-step-tag {{ font-size: 11px; font-weight: 800; color: var(--acc1); }}
  .narr-file {{ font-size: 10.5px; color: var(--fg-subtle); background: var(--code-bg); padding: 1px 6px; border-radius: 5px; }}
  .narr-title {{ font-size: 12.8px; font-weight: 700; }}
  .narr-desc {{ display: none; margin-top: 4px; font-size: 12.2px; color: var(--fg-muted); line-height: 1.5; }}
  .narr-item.active .narr-desc {{ display: block; }}

  .inspector-box {{ border-top: 1px solid var(--border); background: var(--bg-elev); padding: 13px 15px; }}
  .inspector-k {{ font-size: 11.5px; font-weight: 700; color: var(--acc4); margin-bottom: 4px; display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .inspector-title {{ font-size: 14px; font-weight: 800; margin-bottom: 5px; }}
  .inspector-body {{ font-size: 12.5px; color: var(--fg-muted); margin-bottom: 8px; }}
  .file-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .file-chip {{ font-size: 11.5px; padding: 3px 8px; border-radius: 6px; background: var(--code-bg); border: 1px solid var(--border); color: var(--fg); }}

  .gem-list {{ display: flex; flex-direction: column; gap: 12px; }}
  details.gem-card {{ border: 1px solid var(--border); background: var(--bg-panel); border-radius: 14px; overflow: hidden; transition: border-color 0.15s ease, box-shadow 0.15s ease; }}
  details.gem-card[open] {{ border-color: var(--acc1); background: var(--bg-elev); box-shadow: var(--shadow-sm); }}
  details.gem-card summary {{ list-style: none; cursor: pointer; padding: 16px 20px; display: grid; grid-template-columns: auto 1fr auto; gap: 14px; align-items: start; }}
  details.gem-card summary::-webkit-details-marker {{ display: none; }}
  .gem-num {{ width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; font-weight: 800; font-size: 14px; flex-shrink: 0; }}
  .gem-num-1 {{ background: var(--acc1-soft); color: var(--acc1); }}
  .gem-num-2 {{ background: var(--acc2-soft); color: var(--acc2); }}
  .gem-num-3 {{ background: var(--acc4-soft); color: var(--acc4); }}
  .gem-title {{ font-size: 15.5px; font-weight: 800; margin: 0 0 4px; }}
  .gem-oneliner {{ font-size: 13.5px; color: var(--fg-muted); margin: 0; }}
  .gem-toggle {{ font-size: 12px; font-weight: 700; color: var(--acc1); background: var(--acc1-soft); padding: 5px 10px; border-radius: 999px; white-space: nowrap; margin-top: 2px; }}
  details.gem-card[open] .gem-toggle::after {{ content: "{esc(ui['toggle_open'])}"; }}
  details.gem-card:not([open]) .gem-toggle::after {{ content: "{esc(ui['toggle_closed'])}"; }}
  .gem-detail {{ padding: 14px 20px 18px 68px; border-top: 1px dashed var(--border); display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .gem-subcard {{ background: var(--bg-panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; font-size: 13px; }}
  .gem-subcard h4 {{ margin: 0 0 6px; font-size: 12.5px; color: var(--fg); }}
  .gem-subcard p {{ margin: 0; color: var(--fg-muted); font-size: 13px; }}
  .gem-footer {{ grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; font-size: 12.5px; color: var(--fg-muted); }}

  .evo-results-grid, .product-grid {{ display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 20px; align-items: start; }}
  .timeline, .journey-list {{ display: flex; flex-direction: column; gap: 9px; }}
  .stage-row, .journey-row {{ display: grid; grid-template-columns: 82px 1fr; gap: 12px; align-items: start; background: var(--bg-panel); border: 1px solid var(--border); border-radius: 11px; padding: 11px 13px; }}
  .stage-row.deferred {{ opacity: 0.65; border-style: dashed; }}
  .journey-row {{ cursor: pointer; transition: all 0.15s ease; }}
  .journey-row:hover {{ border-color: var(--border-strong); }}
  .journey-row.active {{ border-color: var(--acc1); background: color-mix(in srgb, var(--acc1-soft) 45%, var(--bg-elev)); }}
  .stage-badge {{ font-size: 11.5px; font-weight: 800; padding: 3px 8px; border-radius: 7px; text-align: center; }}
  .st-blue {{ background: var(--acc1-soft); color: var(--acc1); }}
  .st-green {{ background: var(--acc2-soft); color: var(--acc2); }}
  .st-amber {{ background: var(--acc3-soft); color: var(--acc3); }}
  .st-purple {{ background: var(--acc4-soft); color: var(--acc4); }}
  .st-red {{ background: var(--acc5-soft); color: var(--acc5); }}
  .st-neutral {{ background: var(--bg-soft); color: var(--fg-subtle); }}
  .stage-name {{ font-size: 13.5px; font-weight: 700; margin-bottom: 2px; }}
  .stage-desc {{ font-size: 12.5px; color: var(--fg-muted); }}
  .journey-meta {{ margin-top: 6px; display: flex; flex-wrap: wrap; gap: 6px; font-size: 11.5px; color: var(--fg-subtle); }}
  .journey-chip {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 6px; padding: 1px 7px; }}

  .chart-card, .boundary-card {{ background: var(--bg-panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; display: flex; flex-direction: column; gap: 14px; }}
  .metric-tabs, .bound-tabs {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .metric-tab, .bound-tab {{ border: 1px solid var(--border); background: var(--bg-elev); color: var(--fg-muted); padding: 5px 10px; border-radius: 7px; font-size: 12px; font-weight: 600; cursor: pointer; }}
  .metric-tab.active, .bound-tab.active {{ background: var(--acc1); border-color: var(--acc1); color: #fff; }}
  .bars, .bound-list {{ display: flex; flex-direction: column; gap: 10px; }}
  .bar-row {{ display: flex; flex-direction: column; gap: 4px; }}
  .bar-meta {{ display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 700; gap: 8px; }}
  .bar-track {{ height: 12px; background: var(--bg-soft); border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1); }}
  .insight-list {{ display: flex; flex-direction: column; gap: 8px; border-top: 1px solid var(--border); padding-top: 12px; }}
  .insight-item {{ font-size: 12.5px; color: var(--fg-muted); background: var(--bg-elev); border: 1px solid var(--border); border-radius: 9px; padding: 9px 11px; }}
  .insight-item strong {{ color: var(--fg); }}
  .bound-item {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
  .bound-item-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }}
  .bound-item-title {{ font-size: 13px; font-weight: 700; }}
  .bound-item-desc {{ font-size: 12.3px; color: var(--fg-muted); }}

  .map-layers {{ display: grid; grid-template-columns: 1.38fr 0.84fr 0.78fr; gap: 14px; }}
  .layer-col {{ border: 1px solid var(--border); border-radius: 14px; padding: 15px 16px; background: var(--bg-panel); display: flex; flex-direction: column; gap: 10px; }}
  .layer-col.core {{ border-top: 3px solid var(--acc1); }}
  .layer-col.ext {{ border-top: 3px solid var(--acc3); }}
  .layer-col.skip {{ border-top: 3px solid var(--fg-subtle); opacity: 0.86; }}
  .layer-title {{ font-size: 14px; font-weight: 800; display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .layer-title .pill {{ white-space: nowrap; flex-shrink: 0; }}
  .mod-item {{ background: var(--bg-elev); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
  .mod-name {{ font-size: 13px; font-weight: 700; margin-bottom: 3px; }}
  .mod-role {{ font-size: 12.5px; color: var(--fg-muted); margin-bottom: 6px; }}

  .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 12px; }}
  table.comp-table {{ width: 100%; border-collapse: collapse; font-size: 13px; min-width: 740px; }}
  .comp-table th, .comp-table td {{ padding: 12px 14px; text-align: left; border-bottom: 1px solid var(--border); vertical-align: top; }}
  .comp-table th {{ background: var(--bg-soft); font-weight: 700; font-size: 12.5px; color: var(--fg); }}
  .comp-table tr:last-child td {{ border-bottom: none; }}
  .comp-table tr.highlight-row td {{ background: color-mix(in srgb, var(--acc1-soft) 52%, var(--bg-elev)); }}
  .comp-name {{ font-weight: 800; font-size: 13.5px; margin-bottom: 2px; }}
  .comp-tag {{ font-size: 11.5px; color: var(--fg-subtle); }}

  .roadmap-grid {{ display: grid; grid-template-columns: 1.32fr 0.68fr; gap: 18px; }}
  .read-list {{ display: flex; flex-direction: column; gap: 10px; }}
  .read-step {{ display: grid; grid-template-columns: 32px 1fr auto; gap: 12px; align-items: center; background: var(--bg-panel); border: 1px solid var(--border); border-radius: 11px; padding: 11px 14px; }}
  .read-idx {{ width: 28px; height: 28px; border-radius: 50%; background: var(--acc1); color: #fff; display: grid; place-items: center; font-size: 12.5px; font-weight: 800; }}
  .read-time {{ font-size: 11.5px; font-weight: 700; color: var(--fg-subtle); background: var(--bg-soft); padding: 3px 8px; border-radius: 999px; white-space: nowrap; }}
  .quickrun-box {{ background: var(--bg-panel); border: 1px solid var(--border); border-radius: 12px; padding: 15px 16px; display: flex; flex-direction: column; gap: 10px; }}
  pre.cmd {{ margin: 0; padding: 10px 12px; border-radius: 9px; background: var(--code-bg); border: 1px solid var(--border); font-size: 11.8px; overflow-x: auto; line-height: 1.55; color: var(--fg); }}
  .footer-note {{ text-align: center; font-size: 12px; color: var(--fg-subtle); padding-top: 8px; }}

  @media (max-width: 960px) {{
    .example-flow {{ grid-template-columns: 1fr; }}
    .ex-arrow {{ transform: rotate(90deg); }}
    .fact-grid {{ grid-template-columns: repeat(2, 1fr); }}
    .live-grid, .evo-results-grid, .product-grid, .map-layers, .roadmap-grid {{ grid-template-columns: 1fr; }}
    .gem-detail {{ grid-template-columns: 1fr; padding-left: 20px; }}
  }}
</style>
</head>
<body>

<nav class="topnav">
  <div class="topnav-inner">
    <div class="brand">
      <span class="brand-badge">{esc(meta['badge_letter'])}</span>
      <span>{esc(meta['brand_title'])}</span>
    </div>
    <div class="nav-links">
      <a href="#overview">{esc(ui['nav_overview'])}</a>
      <a href="#live-panel">{esc(ui['nav_live'])}</a>
      <a href="#highlights">{esc(ui['nav_highlights'])}</a>
      <a href="#adaptive">{esc(ad['nav_label'])}</a>
      <a href="#repomap">{esc(ui['nav_map'])}</a>
      <a href="#compare">{esc(ui['nav_compare'])}</a>
      <a href="#roadmap">{esc(ui['nav_roadmap'])}</a>
    </div>
    <div class="nav-actions">
      <button class="btn" id="btn-theme" type="button">{esc(theme_btn_label)}</button>
    </div>
  </div>
</nav>

<main class="container">

  <section class="hero" id="overview">
    <div class="pills">
{pills_html}
    </div>
    <h1>{esc(meta['hero_title'])}</h1>
    <p class="hero-lead">{render_inline_md(meta['hero_lead'])}</p>

    <div class="example-box">
      <div class="example-label">● {esc(ex['label'])}</div>
      <div class="example-flow">
{chr(10).join(ex_parts)}
      </div>
    </div>

    <div class="fact-grid">
{facts_html}
    </div>
  </section>

  <section class="section" id="live-panel">
    <div class="section-head">
      <div>
        <div class="section-kicker">LIVE ARCHITECTURE PANEL</div>
        <h2 class="section-title">{esc(lp['title'])}</h2>
        <p class="section-sub">{render_inline_md(lp['subtitle'])}</p>
      </div>
      <div class="panel-controls">
        <button class="btn" id="btn-prev-step" type="button">{esc(ui['prev_step'])}</button>
        <button class="btn btn-primary" id="btn-play" type="button">{esc(ui['pause'])}</button>
        <button class="btn" id="btn-next-step" type="button">{esc(ui['next_step'])}</button>
      </div>
    </div>

    <div class="panel-toolbar">
      <div class="seg-tabs" role="tablist">
{flow_tabs_html}
      </div>
      <span class="pill pill-neutral" id="flow-summary-pill">{esc(first_flow['pill'])}</span>
    </div>

    <div class="live-grid">
      <div class="canvas-frame">
        <div class="canvas-bar">
          <div class="canvas-dots">
            <span class="dot dot-r"></span>
            <span class="dot dot-y"></span>
            <span class="dot dot-g"></span>
            <span class="mono" id="canvas-title" style="margin-left:6px;">{esc(first_flow['title'])}</span>
          </div>
          <span class="status-live" id="status-indicator"><span class="pulse"></span> {esc(ui['live_running'])}</span>
        </div>
        <div class="svg-wrap">
          <svg id="live-svg" viewBox="0 0 820 465" xmlns="http://www.w3.org/2000/svg"></svg>
        </div>
        <div class="canvas-hint">
          <span>{esc(ui['canvas_hint'])}</span>
          <span class="mono">{len(first_flow['nodes'])} {esc(ui['canvas_badge_suffix'])}</span>
        </div>
      </div>

      <div class="side-panel">
        <div class="side-head">
          <span>{esc(ui['narration_title'])}</span>
          <span class="step-counter" id="step-counter">{esc(initial_step_text)}</span>
        </div>
        <div class="narration-list" id="narration-list"></div>
        <div class="inspector-box" id="inspector-box"></div>
      </div>
    </div>
  </section>

  <section class="section" id="highlights">
    <div class="section-head">
      <div>
        <div class="section-kicker">TOP 3 DESIGN HIGHLIGHTS</div>
        <h2 class="section-title">{esc(hl['title'])}</h2>
        <p class="section-sub">{render_inline_md(hl['subtitle'])}</p>
      </div>
      <button class="btn" id="btn-toggle-gems" type="button">{esc(ui['expand_all'])}</button>
    </div>

    <div class="gem-list">
{chr(10).join(gem_cards)}
    </div>
  </section>

{adaptive_html}

  <section class="section" id="repomap">
    <div class="section-head">
      <div>
        <div class="section-kicker">DENOISED REPO MAP</div>
        <h2 class="section-title">{esc(rm['title'])}</h2>
        <p class="section-sub">{render_inline_md(rm['subtitle'])}</p>
      </div>
    </div>

    <div class="map-layers">
{repo_map_html}
    </div>
  </section>

  <section class="section" id="compare">
    <div class="section-head">
      <div>
        <div class="section-kicker">COMPETITIVE LANDSCAPE</div>
        <h2 class="section-title">{esc(comp['title'])}</h2>
        <p class="section-sub">{render_inline_md(comp['subtitle'])}</p>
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

  <section class="section" id="roadmap">
    <div class="section-head">
      <div>
        <div class="section-kicker">30-MINUTE SPEED-LEARNING ROADMAP</div>
        <h2 class="section-title">{esc(road['title'])}</h2>
        <p class="section-sub">{render_inline_md(road['subtitle'])}</p>
      </div>
    </div>

    <div class="roadmap-grid">
      <div class="read-list">
{chr(10).join(read_steps)}
      </div>

      <div class="quickrun-box">
        <div style="font-size:14px;font-weight:800;">{esc(qs['title'])}</div>
{qs_intros}
<pre class="cmd">{esc(qs['cmd'])}</pre>
        <div style="font-size:12px;color:var(--fg-subtle);">{render_inline_md(qs['note'])}</div>
      </div>
    </div>
  </section>

  <div class="footer-note">
    repo-speed-guide v1.0 ({esc(mode_label)}) · {esc(ui['footer_verified'])} <code>{esc(meta['repo_slug'])}</code>{version_tag} (commit <code>{esc(meta['commit'])}</code>) · {esc(ui['footer_offline'])}
  </div>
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
  const statusIndicator = document.getElementById("status-indicator");

  function escHtml(s) {{
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function accentVar(name) {{ return "var(--" + name + ")"; }}
  function accentSoftVar(name) {{ return "var(--" + name + "-soft)"; }}

  function visualUnits(str) {{
    let w = 0;
    for (const ch of String(str)) {{
      w += ch.charCodeAt(0) > 0x2e7f ? 11.2 : 6.4;
    }}
    return w;
  }}

  function renderFlowSvg() {{
    const flow = FLOWS[currentFlowKey];
    const step = flow.steps[currentStepIdx];
    canvasTitleEl.textContent = flow.title;
    flowPillEl.textContent = flow.pill;

    const defs = `
      <defs>
        <marker id="arr-idle" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="var(--wire)" />
        </marker>
        <marker id="arr-active" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="var(--acc1)" />
        </marker>
        <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="3.5" result="blur"/>
          <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
      </defs>`;

    const edgesMarkup = flow.edges.map((e) => {{
      const isActive = step.edge === e.id;
      const stroke = isActive ? "var(--acc1)" : "var(--wire)";
      const width = isActive ? 2.8 : 1.7;
      const dash = e.dashed ? 'stroke-dasharray="5 5"' : "";
      const marker = isActive ? "url(#arr-active)" : "url(#arr-idle)";
      return `<path id="edge-${{escHtml(e.id)}}" d="${{escHtml(e.path)}}" fill="none" stroke="${{stroke}}" stroke-width="${{width}}" ${{dash}} marker-end="${{marker}}" />`;
    }}).join("");

    const nodesMarkup = flow.nodes.map((n) => {{
      const isStepActive = step.node === n.id;
      const isSelected = selectedNodeId === n.id;
      const stroke = isStepActive ? accentVar(n.accent) : (isSelected ? "var(--acc1)" : "var(--border-strong)");
      const strokeW = isStepActive ? 2.6 : (isSelected ? 2 : 1.2);
      const fill = isStepActive ? accentSoftVar(n.accent) : "var(--bg-elev)";
      const filterAttr = isStepActive ? 'filter="url(#glow)"' : "";
      return `
        <g class="node-group" data-node="${{escHtml(n.id)}}">
          <rect class="node-box" x="${{n.x}}" y="${{n.y}}" width="${{n.w}}" height="${{n.h}}" rx="12" fill="${{fill}}" stroke="${{stroke}}" stroke-width="${{strokeW}}" ${{filterAttr}} />
          <rect x="${{n.x + 1}}" y="${{n.y + 12}}" width="4" height="${{n.h - 24}}" rx="2" fill="${{accentVar(n.accent)}}" />
          <text x="${{n.x + 16}}" y="${{n.y + 32}}" fill="var(--fg)" font-size="14" font-weight="800">${{escHtml(n.title)}}</text>
          <text x="${{n.x + 16}}" y="${{n.y + 56}}" fill="var(--fg-muted)" font-size="11.5" font-weight="500">${{escHtml(n.sub)}}</text>
        </g>`;
    }}).join("");

    const labelsMarkup = flow.edges.map((e) => {{
      const isActive = step.edge === e.id;
      const w = Math.max(58, Math.round(visualUnits(e.label) + 18));
      const h = 21;
      return `
        <g>
          <rect x="${{e.lx - w / 2}}" y="${{e.ly - h / 2}}" width="${{w}}" height="${{h}}" rx="6"
            fill="${{isActive ? "var(--acc1)" : "var(--bg-elev)"}}"
            stroke="${{isActive ? "var(--acc1)" : "var(--border)"}}" stroke-width="1" />
          <text x="${{e.lx}}" y="${{e.ly + 4}}" text-anchor="middle"
            fill="${{isActive ? "#ffffff" : "var(--fg-muted)"}}" font-size="10.5" font-weight="700">${{escHtml(e.label)}}</text>
        </g>`;
    }}).join("");

    const ambientDots = flow.edges.map((e) =>
      `<circle class="ambient-dot" data-edge="${{escHtml(e.id)}}" r="3" fill="var(--wire)" opacity="0.55" />`
    ).join("");

    const packetMarkup = `
      ${{ambientDots}}
      <circle id="packet-trail" r="4.8" fill="var(--acc1)" opacity="0.32" />
      <circle id="packet-dot" r="6.2" fill="var(--acc1)" filter="url(#glow)" />
    `;

    svgEl.innerHTML = defs + edgesMarkup + nodesMarkup + labelsMarkup + packetMarkup;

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
    const pathEl = svgEl.querySelector('#edge-' + CSS.escape(step.edge));
    const dot = svgEl.querySelector("#packet-dot");
    const trail = svgEl.querySelector("#packet-trail");
    if (pathEl && dot && trail) {{
      const len = pathEl.getTotalLength();
      const p1 = pathEl.getPointAtLength(len * packetPhase);
      const p0 = pathEl.getPointAtLength(len * Math.max(0, packetPhase - 0.08));
      dot.setAttribute("cx", p1.x.toFixed(1));
      dot.setAttribute("cy", p1.y.toFixed(1));
      trail.setAttribute("cx", p0.x.toFixed(1));
      trail.setAttribute("cy", p0.y.toFixed(1));
    }}
    svgEl.querySelectorAll(".ambient-dot").forEach((ad, idx) => {{
      const eid = ad.getAttribute("data-edge");
      if (eid === step.edge) {{
        ad.setAttribute("opacity", "0");
        return;
      }}
      const ep = svgEl.querySelector('#edge-' + CSS.escape(eid));
      if (!ep) return;
      const len = ep.getTotalLength();
      const ph = (packetPhase * 0.75 + idx * 0.19) % 1;
      const pt = ep.getPointAtLength(len * ph);
      ad.setAttribute("cx", pt.x.toFixed(1));
      ad.setAttribute("cy", pt.y.toFixed(1));
      ad.setAttribute("opacity", "0.55");
    }});
  }}

  function renderNarration() {{
    const flow = FLOWS[currentFlowKey];
    stepCounterEl.textContent = UI.stepFmt.replace("{{i}}", currentStepIdx + 1).replace("{{n}}", flow.steps.length);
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
      <div class="inspector-k">
        <span>${{escHtml(UI.inspectorLabel)}}</span>
        <span>${{escHtml(node.sub)}}</span>
      </div>
      <div class="inspector-title">${{escHtml(node.title)}}</div>
      <div class="inspector-body">${{escHtml(node.role)}}</div>
      <div class="file-chips">
        ${{node.files.map((f) => `<span class="file-chip mono">${{escHtml(f)}}</span>`).join("")}}
      </div>`;
  }}

  function renderAllPanel() {{
    renderFlowSvg();
    renderNarration();
    renderInspector();
  }}

  function startLoop() {{
    if (timer) clearInterval(timer);
    timer = setInterval(() => {{
      if (!isPlaying) return;
      const flow = FLOWS[currentFlowKey];
      currentStepIdx = (currentStepIdx + 1) % flow.steps.length;
      selectedNodeId = flow.steps[currentStepIdx].node;
      packetPhase = 0;
      renderAllPanel();
    }}, 3400);
  }}

  function tickPacket(now) {{
    const dt = (now - lastFrame) / 1000;
    lastFrame = now;
    if (isPlaying) {{
      packetPhase = (packetPhase + dt * 0.55) % 1;
      updatePacketPosition();
    }}
    requestAnimationFrame(tickPacket);
  }}

  document.querySelectorAll(".seg-tab").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll(".seg-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentFlowKey = btn.getAttribute("data-flow");
      currentStepIdx = 0;
      selectedNodeId = FLOWS[currentFlowKey].steps[0].node;
      packetPhase = 0;
      renderAllPanel();
    }});
  }});

  btnPlay.addEventListener("click", () => {{
    isPlaying = !isPlaying;
    btnPlay.textContent = isPlaying ? UI.pause : UI.play;
    statusIndicator.innerHTML = isPlaying
      ? '<span class="pulse"></span> ' + escHtml(UI.liveRunning)
      : '● ' + escHtml(UI.livePaused);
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
    document.querySelectorAll(".metric-tab").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".metric-tab").forEach((b) => b.classList.remove("active"));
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
            <span class="pill ${{escHtml(it.badgeClass)}}" style="margin:0;padding:2px 8px;font-size:11px;">${{escHtml(it.badge)}}</span>
          </div>
          <div class="bound-item-desc">${{escHtml(it.desc)}}</div>
        </div>`).join("");
    }};
    document.querySelectorAll(".bound-tab").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".bound-tab").forEach((b) => b.classList.remove("active"));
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
