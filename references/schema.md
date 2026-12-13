# Data Schema & Customization Reference

## 1. JSON Configuration Schema

`scripts/build_dashboard.py` accepts a JSON configuration file following this schema:

```json
{
  "lang": "zh",
  "company": {
    "name": "Apple",
    "ticker": "AAPL",
    "subtitle": "自由现金流与股价牛熊周期走势",
    "accentColor": "#22ff88",
    "logoSvg": "<svg>...</svg>"
  },
  "financialMetric": {
    "title": "Free Cash Flow",
    "label": "自由现金流",
    "slug": "FCF",
    "actualLegend": "实际自由现金流",
    "forecastLegend": "预期 (e)",
    "prefix": "$",
    "suffix": "B",
    "decimals": 1,
    "tooltipDecimals": 2
  },
  "priceMetric": {
    "title": "Stock Price",
    "label": "股价",
    "tooltipLabel": "股价 (复权)",
    "currency": "$",
    "decimals": 2
  },
  "secondaryMetric": {
    "enabled": false,
    "title": "Forward P/E",
    "label": "预期市盈率",
    "buttonLabel": "预期市盈率 (Forward P/E)",
    "legendLabel": "预期市盈率 (金)",
    "tooltipLabel": "预期市盈率 (Fwd P/E)",
    "prefix": "",
    "suffix": "x",
    "decimals": 1
  },
  "cycles": "auto",
  "points": [
    {
      "label": "Q1 21",
      "fiscal": "FY21 Q2",
      "metric": 23.98,
      "price": 122.15,
      "sec": 28.4,
      "est": false,
      "milestone": "可选里程碑事件标注"
    }
  ]
}
```

### Field Notes

- `lang`: `"zh"` (Chinese UI) or `"en"` (English UI).
- `financialMetric`: Renders as bars on the right axis. Supports positive-only OR negative-to-positive series (e.g., negative Net Income or negative FCF bars render downward from the `0` baseline in rose/red).
  - For percentage metrics (Gross Margin, Operating Margin, YoY growth), set `"prefix": ""` and `"suffix": "%"`.
  - For per-share metrics (EPS), set `"prefix": "$"`, `"suffix": ""`, `"decimals": 2`.
- `secondaryMetric`: Optional second line overlay toggle (`#btnMetricSec`). Set `"enabled": false` (or omit numeric `sec` values) to display a clean Stock Price vs. Financial Metric view without a dead toggle.
- `cycles`: Set to `"auto"` (or omit) to run ZigZag bull/bear turning-point detection automatically (`--cycle-threshold`, default `0.25`), or provide an array of manual cycle objects with `{ id, type, name, span, pct, fromPrice, toPrice, xStart, xEnd, qStart, qEnd, driver }`.
- `ranges`: Optional array of quick filter buttons `[{ "id": "all", "label": "...", "startIdx": 0, "endIdx": 39 }]`. Auto-generated when omitted.
- `knots`: Optional high-density sub-quarterly points `[[xPos, price, sec], ...]` for intra-quarter turning-point precision. When omitted, the renderer interpolates smoothly between quarterly `points`.

## 2. Quick CSV Input (`--csv`)

You can pass `--csv data.csv` alongside CLI metadata flags (`--ticker`, `--company`, `--metric-title`, `--metric-label`, `--metric-prefix`, `--metric-suffix`, `--lang`):

```csv
label,fiscal,metric,price,sec,est,milestone
Q1 22,FY22 Q1,12.4,174.6,27.1,false,
Q2 22,FY22 Q2,10.8,136.7,22.4,false,Fed Rate Shock
Q3 26,FY26 Q3,28.5,,26.0,true,Consensus Estimate
```

- `metric` (or alias `rev`): required numeric value.
- `price`: numeric stock price (leave blank or set `est=true` for consensus forecast bars).
- `sec` (or alias `pe`), `fiscal`, `milestone`: optional columns.

## 3. Built-in Metric Presets (`fetch_stock_data.py --metric`)

| Preset Key | Metric | Unit Formatting | Source Tags |
| :--- | :--- | :--- | :--- |
| `revenue` | Quarterly Revenue | `$B` / `$M` | Total Revenue / SEC XBRL Revenues |
| `net_income` | Net Income | `$B` / `$M` (supports negative) | NetIncomeLoss |
| `gross_profit` | Gross Profit | `$B` / `$M` | GrossProfit |
| `gross_margin` | Gross Margin (%) | `%` | `GrossProfit / Revenue * 100` |
| `operating_income` | Operating Income | `$B` / `$M` (supports negative) | OperatingIncomeLoss |
| `operating_margin` | Operating Margin (%) | `%` | `OperatingIncome / Revenue * 100` |
| `fcf` | Free Cash Flow | `$B` / `$M` (supports negative) | `OperatingCashFlow - CapEx` |
| `rd` | R&D Expense | `$B` / `$M` | ResearchAndDevelopmentExpense |
| `capex` | Capital Expenditure | `$B` / `$M` | PaymentsToAcquirePropertyPlantAndEquipment |
| `eps` | Diluted EPS | `$` / share | EarningsPerShareDiluted |

## 4. Embedding in Google Sites / Notion / Iframes

Generated HTML files are **100% self-contained** with precompiled zero-JS CSS (no Tailwind Play CDN) and require only Google Fonts + `mp4-muxer` CDN (with automatic `unpkg` fallback for MP4 muxing). In Google Sites, choose **Insert -> Embed -> Embed code** (or Full-page embed) and paste the entire generated `.html` file verbatim.
