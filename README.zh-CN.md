<div align="center">

# repo-speed-guide

**仓库 3 分钟速成可视化解读 Skill + 确定性渲染器：把几万文件的陌生大仓变成 100% 离线、会动的交互式导览页。**

[English](README.md) · **简体中文**

[![在线收藏柜台](https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E6%94%B6%E8%97%8F%E6%9F%9C%E5%8F%B0-6%20%E4%B8%AA%202026%20%E9%A1%B6%E6%B5%81%E4%BB%93-2563eb?style=flat-square)](https://kaiykk.github.io/repo-speed-guide/)
[![CI](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B%20%E9%9B%B6%E4%BE%9D%E8%B5%96-0f9d7a?style=flat-square)](scripts/build_guide.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-7c3aed?style=flat-square)](LICENSE)

[进入 6 仓收藏展示柜台](https://kaiykk.github.io/repo-speed-guide/) · [Hindsight（学习评测）](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.zh.html) · [DeepSeek Harness（工具引擎）](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.zh.html) · [Paperclip（多 Agent 产品）](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.zh.html)

</div>

---

### 动态预览 — 3 大 2026 标杆仓库（学习评测 · 工具引擎 · 完整产品）

| 学习与评测（`hindsightai/hindsight` · 浅色信息图风） | 开发工具 / Harness（`deepseek-ai/deepseek-harness` · 暗色面板风） |
| --- | --- |
| [![Hindsight 活架构动态图](docs/assets/hindsight-live.webp)](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.zh.html) | [![DeepSeek Harness 活架构动态图](docs/assets/deepseek-harness-live.webp)](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.zh.html) |
| <sub>**5,932 文件 → 3 分钟看透** · 74/74 路径核验 · [打开中文版](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.html)</sub> | <sub>**26,065 文件 → 3 分钟看透** · 93/93 路径核验 · [打开中文版](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.html)</sub> |

<div align="center">

| 完整产品控制面（`paperclipai/paperclip` · 19,437 文件 → 101/101 路径核验） |
| --- |
| [![Paperclip 活架构动态图](docs/assets/paperclip-live.webp)](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.zh.html) |
| <sub>**AI 公司多 Agent 协同控制面** · [打开中文版](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.html) · [逛完整 6 仓收藏柜台 →](https://kaiykk.github.io/repo-speed-guide/)</sub> |

</div>

> **一句话看懂：** 把任意 GitHub 仓库或本地代码仓丢给装了本 Skill 的 Claude Code / Codex / Cursor / Antigravity → AI 深读真实源码、写出简洁 JSON，本地零依赖脚本逐条核验 **100% 真实源码路径**，确定性渲染出一份**双击就能在浏览器打开、2～3 分钟吃透架构与核心亮点的离线单文件 HTML**。

---

## 2026 顶流仓库「Demo 收藏品展示柜台」（累计 100 万+ Stars）

全部 6 个高复杂度真实大仓（总计 12.9 万+ 文件）均经 `build_guide.py --repo <真实仓> --strict-warnings` **0 虚假路径、0 外部 CDN 链接** 严苛核验，直接点击在线体验：

| 类别 | 解读的 2026 标杆仓库 | 真实体量 | 自适应模式 | 在线交互预览 | JSON 规格 |
| --- | --- | --- | --- | --- | --- |
| **★ 主推 · 学习/记忆** | [`hindsightai/hindsight`](https://github.com/hindsightai/hindsight) | 74.6k ★ · 5,932 文件 | `learning` | [**中文版**](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/hindsight.html) | [ZH](examples/hindsight.zh.guide.json) · [EN](examples/hindsight.en.guide.json) |
| **★ 主推 · 工具/引擎** | [`deepseek-ai/deepseek-harness`](https://github.com/deepseek-ai/deepseek-harness) | 297k ★ · 26,065 文件 | `product` | [**中文版**](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/deepseek-harness.html) | [ZH](examples/deepseek-harness.zh.guide.json) · [EN](examples/deepseek-harness.en.guide.json) |
| **★ 主推 · 产品/应用** | [`paperclipai/paperclip`](https://github.com/paperclipai/paperclip) | 123k ★ · 19,437 文件 | `product` | [**中文版**](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.zh.html) · [English](https://kaiykk.github.io/repo-speed-guide/demos/paperclip.html) | [ZH](examples/paperclip.zh.guide.json) · [EN](examples/paperclip.en.guide.json) |
| **柜台 · 现象级产品** | [`openclaw/openclaw`](https://github.com/openclaw/openclaw) | 396k ★ · 69,807 文件 | `product` | [**中文深度导览**](https://kaiykk.github.io/repo-speed-guide/demos/openclaw.zh.html) | [ZH](examples/openclaw.zh.guide.json) |
| **柜台 · SuperAgent** | [`bytedance/deer-flow`](https://github.com/bytedance/deer-flow) | 86.6k ★ · 4,986 文件 | `product` | [**中文深度导览**](https://kaiykk.github.io/repo-speed-guide/demos/deer-flow.zh.html) | [ZH](examples/deer-flow.zh.guide.json) |
| **柜台 · Jev 生态 #1** | [`NandhaKishorM/laya`](https://github.com/NandhaKishorM/laya) | 36.4k ★ · 2,491 文件 | `learning` | [**中文深度导览**](https://kaiykk.github.io/repo-speed-guide/demos/laya.zh.html) | [ZH](examples/laya.zh.guide.json) |

---

## 为什么做这个 Skill？

市面上绝大多数代码解读工具容易掉进两个极端：
- **太虚：** 纯文字总结全是黑话，看完依然不知道系统怎么运转；
- **太重：** 源码阅读器一上来糊 400 行 `import` 和千节点蜘蛛网，比直接读代码还累。

**`repo-speed-guide` 把阅读顺序彻底拨正**——零代码墙，用 7 个递进式模块带你先建心智模型、再按需钻进源码：

1. **30 秒大白话定性卡** — 一句话定位 + 3 步「输入 → 背后运转 → 产出」真场景 + 4 张速览卡。
2. **活的系统架构面板（Live Architecture Panel）** — 极简 4～6 模块方框 + 发光粒子沿真实主链路流动 + 右侧同步白话旁白 + 点击模块查真实源码路径；支持 2 条核心流切换与浅色/暗色主题互切。
3. **最值得抄作业的 3 个设计亮点（默认折叠）** — 严禁报技术栈菜名，直击最核心的架构取舍、安全机制或省钱杠杆，默认只露 1～2 句，感兴趣再展开深挖。
4. **按仓库类型自适应板块**：
   - **学习 / 研究评测型（`learning`）**：演进里程碑 + 交互式跑分对比条 + 反直觉踩坑发现。
   - **产品 / 工具应用型（`product`）**：6 步端到端旅程 + `外部依赖 / 安全护栏 / 已知局限` 3 Tab 面板。
5. **去噪版「仓库地图」** — 一口气砍掉 50%～90% 目录噪音，分三列直指「核心发动机」「外围配套」「直接跳过」。
6. **同类竞品对比** — 客观放进真实生态坐标，写清优势、代价，以及什么场景反而不该选它。
7. **30 分钟读码路线 + 快速上手** — 只有半小时读源码时，精准列出最值钱的 5 个入口文件。

---

## 30 秒安装为 Agent Skill

原生适配 **Claude Code**、**Codex**、**Cursor**、**Antigravity** 等一切支持 `SKILL.md` 的 Agent。
**运行要求：** Python 3.9+（纯标准库，**无需 `pip`、无需 `npm`、无需额外 API Key**）。

```bash
git clone https://github.com/kaiykk/repo-speed-guide.git ~/.agents/skills/repo-speed-guide

# 如需单独挂载到 Claude Code / Codex：
ln -s ~/.agents/skills/repo-speed-guide ~/.claude/skills/repo-speed-guide
ln -s ~/.agents/skills/repo-speed-guide ~/.codex/skills/repo-speed-guide
```

在任意新会话里直接说：
> 「用 `repo-speed-guide` 帮我解读这个仓库：`https://github.com/owner/repo`」

---

## 命令行构建与可选动态图录制

```bash
git clone https://github.com/kaiykk/repo-speed-guide.git
cd repo-speed-guide

# 零依赖校验并渲染离线单文件 HTML
python3 scripts/build_guide.py \
  --input examples/hindsight.zh.guide.json \
  --out ./hindsight-guide.html \
  --strict-warnings

# 附带 --repo 开启 100% 真实源码路径核验 + Chrome 截屏自检
python3 scripts/build_guide.py \
  --input examples/paperclip.zh.guide.json \
  --repo /path/to/cloned/paperclip \
  --out ./paperclip-guide.html \
  --check-chrome

# 可选：录制活架构面板循环动态 WebP（需 playwright + pillow）
python3 scripts/record_webp.py \
  --html ./paperclip-guide.html \
  --out ./paperclip-live.webp \
  --theme dark
```

---

## 致谢

- 「轻量 Agent Skill + 单 JSON 配置 + 会动的活架构面板」的设计哲学深受 [**ythx-101/live-panel-skill**](https://github.com/ythx-101/live-panel-skill) 启发。
- 收藏柜台的 6 份真实解读示例分别基于 [**hindsightai/hindsight**](https://github.com/hindsightai/hindsight)、[**deepseek-ai/deepseek-harness**](https://github.com/deepseek-ai/deepseek-harness)、[**paperclipai/paperclip**](https://github.com/paperclipai/paperclip)、[**openclaw/openclaw**](https://github.com/openclaw/openclaw)、[**bytedance/deer-flow**](https://github.com/bytedance/deer-flow) 与 [**NandhaKishorM/laya**](https://github.com/NandhaKishorM/laya)，原项目版权归各自作者所有。

## 开源协议

[MIT](LICENSE)
