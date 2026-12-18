<div align="center">

# repo-speed-guide

**仓库 3 分钟速成可视化解读 Skill + 确定性渲染器：把任意陌生代码仓变成 100% 离线、会动的交互式导览页。**

[English](README.md) · **简体中文**

[![在线演示](https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E6%BC%94%E7%A4%BA-GitHub%20Pages-2563eb?style=flat-square)](https://kaiykk.github.io/repo-speed-guide/)
[![CI](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/kaiykk/repo-speed-guide/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B%20%E9%9B%B6%E4%BE%9D%E8%B5%96-0f9d7a?style=flat-square)](scripts/build_guide.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-7c3aed?style=flat-square)](LICENSE)

[在线体验总入口](https://kaiykk.github.io/repo-speed-guide/) · [Tadpole 演示（学习演进型）](https://kaiykk.github.io/repo-speed-guide/demos/tadpole.html) · [RecruitOps 演示（产品工具型）](https://kaiykk.github.io/repo-speed-guide/demos/recruitops.html)

</div>

---

| 浅色信息图风（学习型 · `Tadpole`） | 暗色监控面板风（产品型 · `RecruitOps`） |
| --- | --- |
| ![Tadpole 浅色信息图活架构面板](docs/assets/preview-light.png) | ![RecruitOps 暗色监控面板活架构图](docs/assets/preview-dark.png) |

> **一句话看懂：** 把任意 GitHub 仓库或本地代码目录丢给装了本 Skill 的 Claude Code / Codex / Cursor / Antigravity → AI 深入阅读真实源码、写出一份简洁的 JSON 规格，本地零依赖脚本自动核对 **100% 真实文件路径**，并确定性渲染出一份**双击就能在浏览器打开、2～3 分钟真正看懂仓库的离线单文件 HTML**。

---

## 为什么做这个 Skill？

市面上绝大多数「代码仓解读工具」容易陷入两个极端：
- **太虚：** 纯文字总结堆满术语黑话，看完还是不知道系统到底怎么运转；
- **太重：** 源码阅读器一上来糊你一脸 400 行 `import` 和上千节点蜘蛛网图，认知负担比自己读代码还重。

**`repo-speed-guide` 把阅读顺序彻底拨回正轨**——主界面零代码墙，用 7 个循序渐进的视觉模块帮你先建立心智模型，再按需下钻代码：

1. **30 秒大白话定性卡** — 一句话讲清它在干嘛 + 具象 3 步「输入 → 背后运转 → 最终产物」示例 + 4 张速览卡片。
2. **活的系统架构面板（Live Architecture Panel）** — 固定清爽的 4～6 模块方框（绝不画蜘蛛网），发光数据包沿真实主链路流转 + 右侧同步白话旁白 + 点击任意模块查看职责与真实源码路径；支持 1～3 条核心场景切换，右上角一键切换**浅色信息图风 / 暗色监控面板风**。
3. **最值得抄作业的 3 个设计亮点（默认折叠）** — 严禁把“用了什么框架/数据库”的技术栈拼盘当亮点，必须提炼作者真正值钱的产品取舍、反幻觉机制或工程巧思；默认只露 1～2 句精华，感兴趣再点开深挖。
4. **按仓库类型自适应的专属板块**：
   - **学习 / 实验演进型（`learning`）**：阶段演进时间轴 + 交互式实验成绩对比条形图 + 反直觉踩坑结论。
   - **产品 / 工具应用型（`product`）**：真实用户端到端旅程 + `外部服务依赖 / 安全隐私红线 / 已知硬限制` 3 Tab 清单。
5. **去噪版「仓库地图」** — 帮你先砍掉 50%+ 的测试、CI、打包噪音，只分三列看清「🔥 核心发动机（必看）」「🧩 外围配套」「🧹 直接跳过」。
6. **同类竞品对比** — 把仓库放到真实开源/产品生态坐标里，客观写清优势、代价，以及什么场景反而不该选它。
7. **30 分钟读码路线 + 快速上手** — 如果你只有半小时读源码，按 1→5 顺序列出最值得先看的入口文件。

---

## 在线可点击示例（无需后端，纯离线单文件）

直接点击下方 GitHub Pages 链接在线体验，也可以把生成的 HTML 存到本地双击离线打开：

| 示例页面 | 解读的真实仓库 | 自适应模板 | 页面亮点预览 |
| --- | --- | --- | --- |
| [**Tadpole 速成页**](https://kaiykk.github.io/repo-speed-guide/demos/tadpole.html) | [`shakewingo/Tadpole`](https://github.com/shakewingo/Tadpole) | `learning`（学习型） | 3,500 行无框架 Python Agent、11 阶段演进路线、$140 SFT/EI/GRPO 后训练交互成绩图 |
| [**RecruitOps 速成页**](https://kaiykk.github.io/repo-speed-guide/demos/recruitops.html) | [`849879772/recruitops-agent`](https://github.com/849879772/recruitops-agent) | `product`（产品型） | 1,012 文件秋招桌面工作台、79/79 路径实测核验、6 步用户旅程与 3 栏硬边界清单 |

---

## 30 秒安装为 Agent Skill

适配 **Claude Code**、**Codex**、**Cursor**、**Antigravity** 以及所有支持 `SKILL.md` 的 AI Agent。
**运行环境：** 仅需系统自带的 Python 3.9+（纯标准库）。**无需 `pip`、无需 `npm`、无需额外配 API Key。**

```bash
# 方式 A：安装到通用 Agent 技能目录
git clone https://github.com/kaiykk/repo-speed-guide.git ~/.agents/skills/repo-speed-guide

# 方式 B：按需软链到 Claude Code / Codex（如果你的工具读取各自目录）
ln -s ~/.agents/skills/repo-speed-guide ~/.claude/skills/repo-speed-guide
ln -s ~/.agents/skills/repo-speed-guide ~/.codex/skills/repo-speed-guide
```

装好后，在任意新对话里直接说：

> 「用 `repo-speed-guide` 帮我解读这个仓库：`https://github.com/owner/repo`」

你的 AI Agent 会自动遵循 [SKILL.md](SKILL.md)：深读真实源码、写出结构化 JSON、对照目标仓核对 100% 真实文件路径、生成离线 HTML，并可选调用无头 Chrome 截屏自检。

---

## 命令行直接运行（确定性构建）

也可以直接用本地脚本校验并渲染任意 JSON（包括仓库自带的两份黄金示例）：

```bash
git clone https://github.com/kaiykk/repo-speed-guide.git
cd repo-speed-guide

# 渲染学习型示例
python3 scripts/build_guide.py \
  --input examples/tadpole.guide.json \
  --out ./tadpole-guide.html

# 开启 100% 真实仓库路径核验 + 无头 Chrome 截图自检
python3 scripts/build_guide.py \
  --input examples/recruitops.guide.json \
  --repo /path/to/cloned/recruitops-agent \
  --out ./recruitops-guide.html \
  --check-chrome
```

### 内置工程保障

- **免手算 SVG 坐标：** 节点只需声明 6 个标准槽位（`top-left` / `top-mid` / `top-right` / `mid-right` / `mid-mid` / `bottom-wide`），省略 `path/lx/ly` 即可由内置正交布线引擎自动算出零穿框、零重叠的连线与标签。
- **防 AI 编造路径（`--repo`）：** 校验器会逐条核对节点、亮点、仓库地图与读码路线里引用的每一个相对路径，虚假路径直接阻断构建。
- **中英界面双语（`meta.lang`）：** 在 JSON 中配置 `"lang": "zh"` 或 `"lang": "en"` 即可自动切换整套导航、按钮与标签语言。
- **安全与纯离线门禁：** 自动拦截疑似密钥/私钥泄露、对所有 HTML/SVG/`</script>` 文案执行严格转义防 XSS，并硬性检查产出 HTML 包含 0 条外部 `http(s)://` 资源引用。

---

## 仓库结构

```text
repo-speed-guide/
├── SKILL.md                      # Agent 读仓方法论与 6 条内容铁律
├── schema/
│   └── repo-guide.schema.json    # 严格 JSON Schema（学习型 + 产品型双模式）
├── scripts/
│   ├── validate_guide.py         # 结构、字数防溢出、真实仓库路径与凭据校验器
│   ├── render_guide.py           # 确定性单文件 HTML 渲染器 + 正交自动布线引擎
│   └── build_guide.py            # 一键构建 CLI（校验 → 渲染 → 离线审计 → Chrome 截屏）
├── examples/
│   ├── tadpole.guide.json        # 黄金示例：学习 / 实验演进型仓库
│   └── recruitops.guide.json     # 黄金示例：产品 / 工具应用型仓库
├── docs/                         # GitHub Pages 在线演示与 README 高清截图
├── tests/
│   └── test_guide.py             # 零依赖 Python unittest 回归测试集
└── .github/workflows/ci.yml      # GitHub Actions 自动校验与重建工作流
```

本地运行全套回归测试：

```bash
python3 -m unittest discover -s tests -v
```

---

## 致谢

- 「轻量 Agent Skill + 单 JSON 配置 + 动态活架构面板」的产品思路深受 [**ythx-101/live-panel-skill**](https://github.com/ythx-101/live-panel-skill) 启发。
- 仓库内置的两份真实开源仓解读示例分别基于 [**shakewingo/Tadpole**](https://github.com/shakewingo/Tadpole) 与 [**849879772/recruitops-agent**](https://github.com/849879772/recruitops-agent)，原项目版权归各自作者所有。

## 开源协议

[MIT](LICENSE)
