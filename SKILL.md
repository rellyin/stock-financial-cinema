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

- Data fetcher (Python 3 stdlib + optional `yfinance`): [scripts/fetch_stock_data.py](./scripts/fetch_stock_data.py)
- Static HTML dashboard builder (Python 3 stdlib): [scripts/build_dashboard.py](./scripts/build_dashboard.py)
- Precompiled high-performance HTML template: [templates/dashboard.template.html](./templates/dashboard.template.html)
- JSON/CSV schema & preset documentation: [references/schema.md](./references/schema.md)
- Reference NVDA showcase config: [examples/nvda-revenue.json](./examples/nvda-revenue.json)

## One-Command Workflow

### 1. Parse User Intent

Extract from the user's prompt:
- **Ticker & Company**: e.g. `AAPL`, `NVDA`, `TSLA`, `MSFT`, `0700.HK`, `600519.SS`
- **Primary Financial Metric** (bar axis): `revenue`, `net_income`, `gross_profit`, `gross_margin`, `operating_income`, `operating_margin`, `fcf`, `rd`, `capex`, `eps`, or any custom metric supplied by the user
- **Optional Secondary Metric** (toggleable second line): e.g. Forward P/E, P/S, Debt/Equity (omit/disable if not requested)
- **Lookback Horizon & Language**: default `years=8`, `lang="zh"` for Chinese prompts or `"en"` for English prompts

### 2. Acquire Quarterly Data

Choose the fastest accurate data path:

1. **Automated Fetch (Standard GAAP / Public Metrics)**:
   Run [scripts/fetch_stock_data.py](./scripts/fetch_stock_data.py) from this skill's directory (adjusting `--output` to the user's target working folder):
   ```bash
   python scripts/fetch_stock_data.py \
     --ticker AAPL \
     --metric fcf \
     --years 8 \
     --lang zh \
     --output aapl-fcf.json
   ```
   Supported `--metric` presets: `revenue`, `net_income`, `gross_profit`, `gross_margin`, `operating_income`, `operating_margin`, `fcf`, `rd`, `capex`, `eps`.
   - Zero third-party dependencies for US stocks (Yahoo Finance v8 monthly prices + SEC EDGAR XBRL quarterly facts, automatically deriving standalone Q4 when 10-K reports full-year totals).
   - If `yfinance` is installed in Python, non-US tickers (`.HK`, `.SS`, `.SZ`, `.L`, etc.) also work out of the box.

2. **User-Provided CSV / Table or Custom KPI / Analyst Forecasts**:
   If the user pastes a CSV/table, requests a segment KPI (e.g., Cloud Revenue, EV Deliveries), or asks to include consensus forecasts (`est: true`), follow [references/schema.md](./references/schema.md) to assemble either a `data.csv` or `data.json` config. Optionally enrich `cycles` or add concise `milestone` annotations on major inflection quarters.

### 3. Build the Self-Contained Dashboard HTML

Run [scripts/build_dashboard.py](./scripts/build_dashboard.py):

```bash
python scripts/build_dashboard.py \
  --config aapl-fcf.json \
  --output aapl-fcf-dashboard.html
```

Or build directly from CSV + metadata flags:

```bash
python scripts/build_dashboard.py \
  --csv custom.csv \
  --ticker TSLA \
  --company "Tesla" \
  --metric-title "Free Cash Flow" \
  --metric-label "自由现金流" \
  --metric-prefix "$" \
  --metric-suffix "B" \
  --lang zh \
  --output tsla-fcf-dashboard.html
```

Key automatic behaviors:
- Leaving `"cycles": "auto"` (or omitting `cycles`) triggers ZigZag bull/bear cycle detection (`--cycle-threshold 0.25`) with automatic driver summaries and bottom focus cards.
- Negative-to-positive series (such as Net Income or Free Cash Flow) automatically draw a `0` baseline with downward rose bars for negative quarters and safe YoY/QoQ formatting.
- The generated HTML works standalone in any modern browser AND inside Google Sites full-page embed (`Insert -> Embed -> Embed code`).

### 4. Validate & Deliver

1. Verify the generated HTML builds cleanly and contains zero JavaScript syntax errors before presenting it:
   - Confirm file size > 40 KB and contains `DASHBOARD_CONFIG`.
   - If `node` is installed locally, extract the inline `<script>` body to a temporary `.js` file, run `node --check`, verify exit code `0`, and remove the temporary file.
2. Provide the user with:
   - Clickable path to the generated `.html` file.
   - Summary of covered quarters, detected bull/bear cycles, and interactive features (linear/log scale, cycle focus cards, symphonic BGM, 1080P MP4/WebM export).
   - Quick note that in the browser UI they can choose **MP4** or **WebM** next to **生成史诗视频 (1080P)** / **Export Video (1080P)** to export a 1920x1080 video with synchronized orchestral audio.
