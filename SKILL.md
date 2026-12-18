---
name: repo-speed-guide
description: Turn any unfamiliar GitHub repository or local codebase (learning/research or product/tool) into a 100% offline, single-file interactive HTML speed-guide in 3 minutes. Includes a 30-second plain-language overview, animated Live Architecture Panel with flowing packets, collapsible Top 3 design highlights, mode-adaptive evolution/journey views, a denoised repo map, competitive landscape comparison, and a 30-minute code reading roadmap.
---

# `repo-speed-guide` — 3-Minute Visual Repo Speed-Guide Skill

Turn an unfamiliar repository into a self-contained offline HTML page that lets a reader understand **what it does, how it actually runs, and the 3 design ideas worth stealing** within 2–3 minutes.

This skill uses a two-stage pipeline:
1. **AI deep reading → structured JSON**: Read real source code and design docs (never just guess from README), then author one concise `<repo>.guide.json` following `schema/repo-guide.schema.json`.
2. **Deterministic Python validator & renderer → offline HTML**: Run `scripts/build_guide.py` (Python 3.9+ standard library only — zero `pip`, `npm`, or API key required) to verify every cited file path against the real repository and render a single-file interactive HTML page.

---

## Workflow (4 Steps)

### Step 1: Acquire & Classify the Repository (Read Source, Not Just README)

1. **Read-only copy**: If given a GitHub URL, shallow-clone (`git clone --depth 1`) to a temporary directory. If given a local folder, inspect read-only without modifying target repo files.
2. **Record ground truth**: Capture `owner/repo`, exact commit (`git rev-parse --short=12 HEAD`), total file count, and key directory counts.
3. **Choose `meta.mode`**:
   - `"learning"` — tutorials, from-scratch implementations, research/experiment repos: Section 4 renders an **Evolution Timeline + Interactive Benchmark Bars + Counter-intuitive Insights**.
   - `"product"` — desktop/web apps, CLI tools, vertical AI agents: Section 4 renders an **End-to-End User Journey + 3-Tab Dependencies / Safety / Hard Limits Panel**.
4. **Choose `meta.lang`**: `"zh"` for Chinese guides, `"en"` for English guides (matches user prompt language).
5. **Inspect real code**: Read `README.md`, architecture/design docs, entrypoints, core loop/pipeline, safety/verification/approval logic, and tool registries. Verify exact counts and behaviors directly in code rather than copying stale README claims.

### Step 2: Author `<repo>.guide.json`

Reference the contract and two golden examples bundled in this skill:
- Schema: [schema/repo-guide.schema.json](schema/repo-guide.schema.json)
- Learning example: [examples/hindsight.en.guide.json](examples/hindsight.en.guide.json) / [examples/laya.zh.guide.json](examples/laya.zh.guide.json)
- Product / Tool example: [examples/paperclip.en.guide.json](examples/paperclip.en.guide.json) / [examples/deepseek-harness.en.guide.json](examples/deepseek-harness.en.guide.json)

Follow these **6 non-negotiable content rules**:

1. **Plain language + concrete example first**: Explain what problem the repo solves without jargon. `example.steps` must show a concrete 3-step `Input → Under the Hood → Output` scenario.
2. **Top 3 Design Highlights must be genuinely insightful (no tech-stack buzzword lists)**:
   - Bad: *"Uses Electron + FastAPI + PostgreSQL"*.
   - Good: Distill real architectural trade-offs, anti-hallucination guardrails, cost-filtering funnels, or counter-intuitive benchmark lessons, with concrete takeaways on how to reuse the pattern and real file paths.
3. **Keep the Live Architecture Panel uncluttered**:
   - Provide **2 core operational flows** (e.g. main runtime loop + background/training/approval loop).
   - Keep each flow to **4–6 module boxes** (never a 50-node hairball). Use standard slots (`top-left`, `top-mid`, `top-right`, `mid-right`, `mid-mid`, `bottom-wide`) and omit `path/lx/ly` to let the orthogonal auto-router lay out clean non-overlapping wires.
4. **Every cited file path must exist in the repository**:
   - All paths in `nodes[].files`, `highlights.items[].source_files`, `highlights.items[].doc_refs`, `repo_map.*.items[].files`, and `roadmap.steps[].files` are verified by `validate_guide.py --repo`. Never fabricate paths or drop parent directories.
5. **Denoise the Repo Map**:
   - Cut 50%+ directory noise into 3 columns: Core Engine (must read), Supporting Modules (optional), Skip for Now (tests/CI/packaging). Keep column badges short so headers stay single-line.
6. **Fair Competitive Landscape**:
   - Compare against 3–4 realistic alternatives, honestly stating both strengths and **trade-offs / when NOT to pick this repo**.

### Step 3: Validate, Render & Self-Check

Locate this skill directory and run `scripts/build_guide.py`:

```bash
python3 scripts/build_guide.py \
  --input /tmp/<slug>.guide.json \
  --repo /path/to/cloned-repo \
  --out ./<slug>-guide.html \
  --check-chrome
```

The command enforces:
- Schema structure, mode completeness, and SVG label width limits;
- 100% real repo path verification (`--repo`);
- Credential/secret hygiene and zero external CDN/network links in the output HTML;
- Optional headless Chrome screenshots (`--check-chrome`) to confirm zero overlaps or console errors.

If validation fails, fix the JSON and re-run — never bypass validation.

### Step 4: Deliver

- Write the output HTML to the user-requested path (or `./<slug>-guide.html` by default).
- Clean up any temporary clone directory.
- Share the output file link and a concise summary of the Top 3 design highlights.
