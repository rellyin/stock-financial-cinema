# Stock Financial Cinema Skill

[English](#english) | [中文说明](#中文说明)

An Agent Skill & zero-dependency Python generator that turns **any stock ticker + any financial metric trend** into a smooth, 60FPS interactive HTML visualization terminal with automatic bull/bear cycle detection, procedural symphonic soundtrack, and **1080P MP4 / WebM video export** — with just one prompt.

---

## 中文说明

只需一句话指令（例如：*“用英伟达近 10 年股价走势和季度自由现金流做一个动态可视化页面”* 或 *“帮我生成特斯拉股价与毛利率变化的可导出视频看板”*），即可让支持 Skill 的 AI 助手（Antigravity、Claude Code 等）自动拉取或整理季度财报与复权股价数据，并生成 **单文件、零卡顿、可直接内嵌 Google Sites 并支持 1080P MP4/WebM 导出的互动看板**。

### 核心特性

- **双轴分层离屏渲染 (60FPS)**：静态坐标轴、发光牛熊曲线、渐变柱状图与圆点精灵均采用离屏 Canvas 缓存与零回流 GPU Tooltip，高刷屏下拖拽与时间轴推演流畅不卡顿。
- **任意股票与财务指标通用**：支持正负双向柱状图（净利润、自由现金流、营业利润等负值季度自动向下绘制），自动计算坐标轴刻度，支持百分比（毛利率/营业利润率）与每股指标（EPS）。
- **自动牛熊周期识别**：内置 ZigZag 波峰波谷检测引擎，自动划分牛/熊区间、计算涨跌幅并生成底部聚焦卡片与背景高亮带。
- **程序化交响配乐 (Web Audio API)**：随牛熊周期切换与财务规模扩张实时变奏的低音、弦乐、铜管与太鼓音效，并在周期拐点触发震撼重音。
- **真 1080P MP4 / WebM 双引擎导出**：
  - **MP4 模式**：优先采用浏览器原生硬件 **WebCodecs (`VideoEncoder` + `AudioEncoder`) + `mp4-muxer`** 封装 `fastStart` 标准 `.mp4`（含 48kHz 立体声 AAC/Opus 音频与兼容修复后的 MediaRecorder MP4 回退）。
  - **WebM 模式**：30FPS 节拍控制的 VP9/VP8 + Opus 录制。
- **零外部编译 / 零框架依赖**：模板内联预编译静态 CSS（无需 Tailwind CDN 运行时解析），生成脚本仅依赖 Python 3 标准库（美股默认直连 SEC EDGAR XBRL + Yahoo Finance Chart；安装 `yfinance` 后还可自动抓取港股、A 股及全球市场）。

### 目录结构

```text
stock-financial-cinema/
├── SKILL.md                        # Agent Skill 主规范（一行触发全流程）
├── README.md
├── LICENSE                           # MIT License
├── scripts/
│   ├── generate.py                   # 一键合一入口：抓取 + 生成 HTML + 内部 JS 语法校验（单条命令完成）
│   ├── fetch_stock_data.py           # 股价 + 财报指标抓取脚本（Python 3 标准库 + 可选 yfinance）
│   └── build_dashboard.py            # JSON / CSV -> 单文件 HTML 看板生成脚本
├── templates/
│   └── dashboard.template.html       # 高性能通用看板模板（含离屏缓存、Web Audio、1080P MP4/WebM 导出）
├── references/
│   └── schema.md                     # 数据结构规范、CSV 列定义与内嵌指南
└── examples/
    └── nvda-revenue.json             # NVIDIA (NVDA) 季度收入与股价牛熊周期完整示例数据
```

### 安装方法

#### 1. 在 Antigravity 中安装（全局生效）

```bash
git clone https://github.com/rellyin/stock-financial-cinema.git ~/.gemini/config/skills/stock-financial-cinema
```

*(Windows PowerShell 可克隆到 `$env:USERPROFILE\.gemini\config\skills\stock-financial-cinema`；如仅用于单个项目，可放入项目根目录 `.agents/skills/stock-financial-cinema`。)*

#### 2. 在 Claude Code / 通用 Agent 工具中安装

```bash
git clone https://github.com/rellyin/stock-financial-cinema.git ~/.claude/skills/stock-financial-cinema
```

*(可选：如需支持港股/A 股自动拉取，执行 `pip install yfinance`；美股可直接零依赖运行。)*

### 一句话指令示例

安装后，直接在对话中输入：
- **“帮我用 AAPL 最近 8 年股价走势和自由现金流趋势生成一个动态可视化页面”**
- **“用 MSFT 的季度净利润和股价变化做个能导出 1080P MP4 视频的看板”**
- **“基于这份 CSV 做出特斯拉毛利率和股价牛熊周期的英文可视化页面”**

### 命令行一键生成（单条命令）

```bash
# 一键拉取特斯拉 (TSLA) 近 9 年季度营收 + 股价并生成单文件 HTML 看板
python scripts/generate.py --ticker TSLA --metric revenue --years 9 --lang zh --output tsla-revenue.html

# 一键拉取苹果 (AAPL) 近 8 年自由现金流 + 股价
python scripts/generate.py --ticker AAPL --metric fcf --years 8 --lang zh --output aapl-fcf.html

# 或直接运行内置 NVDA 示例
python scripts/generate.py --config examples/nvda-revenue.json --output nvda-demo.html
```

---

## English

Generate an interactive, broadcast-grade 60FPS HTML dashboard and **1080P MP4 / WebM video** pairing **any stock's price trajectory with any quarterly financial metric** from a single prompt.

### Highlights

- **Offscreen Layered Canvas Engine**: Caches static gridlines, neon bull/bear glow lines, gradients, and dot sprites offscreen for smooth scrubbing and 60FPS playback.
- **Any Financial Metric**: Supports Revenue, Net Income, Free Cash Flow (with negative-bar support below `0`), Gross Margin `%`, Operating Margin `%`, R&D, CapEx, Diluted EPS, and custom KPIs via JSON or CSV.
- **Auto Bull/Bear Cycle Detection**: Built-in ZigZag pivot detector automatically identifies bull/bear spans, `%` moves, and clickable cycle focus cards.
- **Procedural Symphonic Web Audio + 1080P Video Export**: WebCodecs (`VideoEncoder`/`AudioEncoder`) + `mp4-muxer` fast-start MP4 pipeline plus 48kHz stereo MediaRecorder MP4/WebM export.
- **Zero-Dependency Python CLI**: Uses Python 3 stdlib out of the box (Yahoo Finance Chart + SEC EDGAR XBRL for US equities; optional `yfinance` for global equities).

### Quick Start (Single Command)

```bash
python scripts/generate.py --ticker TSLA --metric revenue --years 9 --lang en --output tsla-dashboard.html
```
