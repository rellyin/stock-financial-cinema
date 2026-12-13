---
name: stock-financial-cinema
description: >-
  Generate high-performance, self-contained HTML financial visualization
  dashboards and 1080P MP4/WebM cinema video exports pairing any stock's
  price history (with automatic bull/bear cycle detection) against any
  quarterly financial metric (Revenue, Net Income, Free Cash Flow, Gross
  Margin, EPS, R&D, CapEx, or custom KPIs). Use whenever the user asks to
  visualize a stock's price vs. a financial trend, create an animated
  earnings/valuation dashboard, or generate a stock video chart from one
  prompt.
---

# Stock Financial Cinema Skill

Turn any stock ticker and any financial metric into a single-file, zero-lag 60FPS interactive HTML dashboard featuring dual-axis Canvas rendering, automatic bull/bear cycle detection, procedural symphonic Web Audio scoring, and native 1080P MP4 (WebCodecs + `mp4-muxer`) / WebM video export.

## Bundled Files

- **Unified 1-command entrypoint**: [scripts/generate.py](./scripts/generate.py) *(fetches data, detects bull/bear cycles, builds HTML, and runs `node --check` internally)*
- Standalone data fetcher: [scripts/fetch_stock_data.py](./scripts/fetch_stock_data.py)
- Standalone HTML builder: [scripts/build_dashboard.py](./scripts/build_dashboard.py)
- Precompiled high-performance HTML template: [templates/dashboard.template.html](./templates/dashboard.template.html)
- JSON/CSV schema & preset documentation: [references/schema.md](./references/schema.md)
- Reference NVDA showcase config: [examples/nvda-revenue.json](./examples/nvda-revenue.json)

## Zero-Friction Execution Rules (At Most 1 Shell Command)

Follow these rules strictly to avoid unnecessary tool-approval prompts for the user:

1. **Always use [scripts/generate.py](./scripts/generate.py) as ONE single shell command** — it already fetches quarterly prices & financials, builds the standalone HTML, and runs `node --check` internally (`js_check=PASS`).
2. **DO NOT** run ad-hoc `python -c` inline scripts to transform data or assemble JSON/HTML.
   - If you need custom/segment KPIs or analyst consensus forecasts not covered by the built-in `--metric` presets, write `data.json` (or `data.csv`) directly with your file-writing tool per [references/schema.md](./references/schema.md), and then run `python scripts/generate.py --config data.json --output <out.html>` once.
3. **DO NOT** run extra shell verification commands (`node --check`, `ls`, `cat`, `Select-String`) after `scripts/generate.py` outputs `js_check=PASS`.

## One-Command Workflow

### Path A: Standard Public Financial Metric (Single Command)

Run from this skill's directory (pointing `--output` to the desired HTML file):

```bash
python scripts/generate.py \
  --ticker TSLA \
  --metric revenue \
  --years 9 \
  --lang zh \
  --output tsla-revenue-dashboard.html
```

Supported `--metric` presets: `revenue`, `net_income`, `gross_profit`, `gross_margin`, `operating_income`, `operating_margin`, `fcf`, `rd`, `capex`, `eps`.
- US stocks automatically pull full 8–10+ year single-quarter GAAP history from SEC EDGAR XBRL + monthly adjusted prices from Yahoo Finance Chart using Python 3 standard library alone (deriving standalone Q4 = FY − Q1..Q3 when needed).
- Non-US tickers (`.HK`, `.SS`, `.SZ`, `.L`, etc.) automatically use `yfinance` if installed.

### Path B: Custom CSV / JSON / Consensus Forecasts (Write File + Single Command)

If the user supplies a CSV/table, asks for segment metrics (e.g., Data Center Revenue, Cloud Revenue), or requests forward consensus estimates (`est: true`), write `data.json` or `data.csv` with your file-writing tool per [references/schema.md](./references/schema.md), then run once:

```bash
python scripts/generate.py --config data.json --output custom-dashboard.html
```

*(Or `--csv custom.csv --ticker ... --company ... --metric-title ... --metric-label ... --metric-prefix "$" --metric-suffix "B" --lang zh --output custom-dashboard.html`.)*

### Deliver

When `scripts/generate.py` prints `[OK] Generated ... | js_check=PASS`:
- Share the clickable `.html` path immediately.
- Summarize the covered quarter span (`span=`), detected bull/bear cycles (`cycles=`), and remind the user they can click **生成史诗视频 (1080P)** / **Export Video (1080P)** with **MP4** or **WebM** selected inside the browser.
