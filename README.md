<div align="center">

# repo-speed-guide

**Agent skill + deterministic renderer: turn any unfamiliar codebase into an interactive, 100% offline 3-minute visual guide.**

**English** · [简体中文](README.zh-CN.md)

[![Live Demos](https://img.shields.io/badge/Live%20Demos-GitHub%20Pages-2563eb?style=flat-square)](https://kaiykk.github.io/repo-speed-guide/)
[![CI](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B%20Stdlib%20Only-0f9d7a?style=flat-square)](scripts/build_guide.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-7c3aed?style=flat-square)](LICENSE)

[Try Live Demos](https://kaiykk.github.io/repo-speed-guide/) · [Tadpole Demo (Learning)](https://kaiykk.github.io/repo-speed-guide/demos/tadpole.html) · [RecruitOps Demo (Product)](https://kaiykk.github.io/repo-speed-guide/demos/recruitops.html)

</div>

---

| Light Infographic Mode (`learning` · `Tadpole`) | Dark Panel Mode (`product` · `RecruitOps`) |
| --- | --- |
| ![Tadpole light infographic live panel](docs/assets/preview-light.png) | ![RecruitOps dark monitoring live panel](docs/assets/preview-dark.png) |

> **One sentence:** Drop any GitHub repo or local folder into Claude Code, Codex, Cursor, or Antigravity with this skill → your agent reads the real source code, writes one concise JSON spec, verifies every cited file path against the repo, and renders a **single-file, zero-CDN interactive HTML guide** you can understand in 3 minutes.

---

## Why This Exists

Most "codebase explainer" tools fail newcomers in one of two opposite ways:
- **Too shallow:** Plain-text README summaries repeat buzzwords and leave you with no mental model of how the system actually runs.
- **Too heavy:** Code-first explorers throw 400 lines of `import` statements and 1,000-node hairball graphs in your face on second one.

**`repo-speed-guide` fixes the reading order.** Instead of a code wall, every generated HTML walks you through 7 clean, progressive layers:

1. **30-Second Plain-Language Overview** — What it does + a concrete 3-step `Input → Under the Hood → Output` example + 4 quick-fact cards.
2. **Live Architecture Panel** — 4–6 core module boxes (never a hairball), glowing data packets flowing along real execution paths, synchronized plain-language narration, and click-to-inspect real file paths. Supports 1–3 switchable flows and Light / Dark themes.
3. **Top 3 Design Highlights (Collapsible)** — The 3 architectural or product decisions actually worth stealing (strictly banned from listing surface tech stacks), collapsed to 1–2 crisp sentences by default and expandable for deep dives.
4. **Mode-Adaptive Deep Section** — Automatically switches layout based on repository type:
   - **`learning` mode** (tutorials, research, experiments): Evolution Timeline + Interactive Benchmark Comparison Bars + Counter-intuitive Findings.
   - **`product` mode** (desktop/web apps, CLI tools, vertical agents): End-to-End User Journey + 3-Tab Dependencies / Safety Guardrails / Hard Limits Explorer.
5. **Denoised Repo Map** — Cuts 50%+ test/CI/packaging noise into 3 crisp columns: *Core Engine (Must Read)*, *Supporting Modules*, and *Skip for Now*.
6. **Competitive Landscape** — Places the repo honestly against 3–4 alternatives, including trade-offs and when *not* to choose it.
7. **30-Minute Code Reading Roadmap + Quick Start** — The exact 3–6 entry files to read in order if you only have half an hour.

---

## Live Interactive Demos (Zero Backend, 100% Offline)

Open directly in your browser on GitHub Pages — or download the HTML files and double-click offline:

| Demo | Repo Analyzed | Mode | Highlights Inside |
| --- | --- | --- | --- |
| [**Tadpole Guide**](https://kaiykk.github.io/repo-speed-guide/demos/tadpole.html) | [`shakewingo/Tadpole`](https://github.com/shakewingo/Tadpole) | `learning` | 3,500-LOC framework-free Python agent, 11-stage timeline, $140 SFT vs EI vs GRPO benchmark charts |
| [**RecruitOps Guide**](https://kaiykk.github.io/repo-speed-guide/demos/recruitops.html) | [`849879772/recruitops-agent`](https://github.com/849879772/recruitops-agent) | `product` | 1,012-file desktop agent workbench, 79/79 verified repo paths, 6-step user journey & 3-tab hard boundaries |

---

## Install as an Agent Skill (30 Seconds)

Works out of the box with **Claude Code**, **Codex**, **Cursor**, **Antigravity**, and any agent supporting `SKILL.md`.
**Requirements:** Python 3.9+ (standard library only). **No `pip`, no `npm`, no separate API key.**

```bash
# Option A: Install for Claude Code / Codex / universal .agents skills
git clone https://github.com/kaiykk/repo-speed-guide.git ~/.agents/skills/repo-speed-guide

# Option B: Symlink into Claude Code or Codex specifically (if needed)
ln -s ~/.agents/skills/repo-speed-guide ~/.claude/skills/repo-speed-guide
ln -s ~/.agents/skills/repo-speed-guide ~/.codex/skills/repo-speed-guide
```

Then in any agent session, just ask:

> *"Use `repo-speed-guide` to create a 3-minute visual guide for `https://github.com/owner/repo`."*

Your agent will follow [SKILL.md](SKILL.md): inspect the real codebase, author a structured JSON spec, validate every file path against the repository, render the offline HTML, and optionally verify layout via headless Chrome.

---

## CLI Usage (Direct / Reproducible Builds)

You can also run the validator and renderer directly on any JSON spec (including the bundled examples):

```bash
git clone https://github.com/kaiykk/repo-speed-guide.git
cd repo-speed-guide

# Build the Learning-mode demo
python3 scripts/build_guide.py \
  --input examples/tadpole.guide.json \
  --out ./tadpole-guide.html

# Build with 100% real repository path verification + optional headless Chrome screenshot check
python3 scripts/build_guide.py \
  --input examples/recruitops.guide.json \
  --repo /path/to/cloned/recruitops-agent \
  --out ./recruitops-guide.html \
  --check-chrome
```

### What `build_guide.py` Guarantees

- **Zero hand-crafted SVG coordinates needed:** Assign nodes to 6 clean slots (`top-left`, `top-mid`, `top-right`, `mid-right`, `mid-mid`, `bottom-wide`) and omit `path/lx/ly` — the built-in orthogonal router automatically draws non-overlapping wires and labels.
- **Anti-hallucination path verification (`--repo`):** Every file path listed across nodes, highlights, repo map, and roadmap is checked against the real target repository. Fabricated paths fail the build immediately.
- **Bilingual UI chrome (`meta.lang`):** Set `"lang": "en"` or `"lang": "zh"` in your JSON to switch all navigation, buttons, and labels cleanly.
- **Strict security & offline hygiene:** Blocks leaked secret patterns (`sk-...`, private keys, tokens), escapes all HTML/SVG/`</script>` payloads against XSS, and fails if any external `http(s)://` asset reference appears in the rendered HTML.

---

## Repository Layout

```text
repo-speed-guide/
├── SKILL.md                      # Agent instructions & 6 content quality rules
├── schema/
│   └── repo-guide.schema.json    # Formal JSON Schema (learning + product modes)
├── scripts/
│   ├── validate_guide.py         # Structural, width, real-repo-path & secret validator
│   ├── render_guide.py           # Deterministic single-file HTML renderer + auto-router
│   └── build_guide.py            # End-to-end CLI (validate -> render -> offline & Chrome audit)
├── examples/
│   ├── tadpole.guide.json        # Golden example: learning / research repo
│   └── recruitops.guide.json     # Golden example: product / desktop tool repo
├── docs/                         # GitHub Pages live demos & screenshots
├── tests/
│   └── test_guide.py             # Zero-dependency unittest suite
└── .github/workflows/ci.yml      # CI verification on Python 3.10 & 3.12
```

Run the test suite locally:

```bash
python3 -m unittest discover -s tests -v
```

---

## Credits & Inspiration

- The lightweight *"Agent Skill + single JSON config + deterministic animated live panel"* philosophy was directly inspired by [**ythx-101/live-panel-skill**](https://github.com/ythx-101/live-panel-skill).
- The two bundled golden demos analyze real open-source repositories: [**shakewingo/Tadpole**](https://github.com/shakewingo/Tadpole) and [**849879772/recruitops-agent**](https://github.com/849879772/recruitops-agent). All rights to those projects belong to their respective authors.

## License

[MIT](LICENSE)
