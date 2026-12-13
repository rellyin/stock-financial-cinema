#!/usr/bin/env python3
"""
Fetch historical quarterly stock prices and financial statement metrics for a
ticker and output a ready-to-build JSON config for build_dashboard.py.

Works with Python 3 standard library alone (Yahoo Finance v8 + SEC EDGAR XBRL
for US equities), and automatically uses `yfinance` if installed for broader
global ticker coverage (HK, A-shares, EU, etc.).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

METRIC_PRESETS: dict[str, dict[str, Any]] = {
    "revenue": {
        "title": "Revenue",
        "zh_label": "季度收入",
        "en_label": "Revenue",
        "kind": "currency",
        "yf_keys": ["Total Revenue", "Operating Revenue"],
        "sec_tags": [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
        ],
    },
    "net_income": {
        "title": "Net Income",
        "zh_label": "净利润",
        "en_label": "Net Income",
        "kind": "currency",
        "yf_keys": ["Net Income", "Net Income Common Stockholders"],
        "sec_tags": ["NetIncomeLoss", "ProfitLoss"],
    },
    "gross_profit": {
        "title": "Gross Profit",
        "zh_label": "毛利润",
        "en_label": "Gross Profit",
        "kind": "currency",
        "yf_keys": ["Gross Profit"],
        "sec_tags": ["GrossProfit"],
    },
    "gross_margin": {
        "title": "Gross Margin",
        "zh_label": "毛利率",
        "en_label": "Gross Margin",
        "kind": "percent",
        "numerator": "gross_profit",
        "denominator": "revenue",
    },
    "operating_income": {
        "title": "Operating Income",
        "zh_label": "营业利润",
        "en_label": "Operating Income",
        "kind": "currency",
        "yf_keys": ["Operating Income", "Total Operating Income As Reported"],
        "sec_tags": ["OperatingIncomeLoss"],
    },
    "operating_margin": {
        "title": "Operating Margin",
        "zh_label": "营业利润率",
        "en_label": "Operating Margin",
        "kind": "percent",
        "numerator": "operating_income",
        "denominator": "revenue",
    },
    "fcf": {
        "title": "Free Cash Flow",
        "zh_label": "自由现金流",
        "en_label": "Free Cash Flow",
        "kind": "derived_fcf",
        "yf_keys": ["Free Cash Flow"],
        "yf_ocf_keys": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
        "yf_capex_keys": ["Capital Expenditure", "Purchase Of PPE"],
        "sec_ocf_tags": ["NetCashProvidedByUsedInOperatingActivities"],
        "sec_capex_tags": [
            "PaymentsToAcquirePropertyPlantAndEquipment",
            "CapitalExpendituresIncurredButNotYetPaid",
        ],
    },
    "rd": {
        "title": "R&D Expense",
        "zh_label": "研发费用",
        "en_label": "R&D Expense",
        "kind": "currency",
        "yf_keys": ["Research And Development"],
        "sec_tags": ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"],
    },
    "capex": {
        "title": "CapEx",
        "zh_label": "资本开支",
        "en_label": "CapEx",
        "kind": "currency_abs",
        "yf_keys": ["Capital Expenditure", "Purchase Of PPE"],
        "sec_tags": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    },
    "eps": {
        "title": "Diluted EPS",
        "zh_label": "每股收益 (EPS)",
        "en_label": "Diluted EPS",
        "kind": "per_share",
        "yf_keys": ["Diluted EPS", "Basic EPS"],
        "sec_tags": ["EarningsPerShareDiluted", "EarningsPerShareBasic"],
    },
}

DEFAULT_SEC_UA = "StockFinancialCinemaSkill/1.0 (https://github.com/stock-financial-cinema)"
DEFAULT_WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36"


def http_get_json(url: str, user_agent: str = DEFAULT_WEB_UA, timeout: int = 20) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def quarter_key_from_date(d: dt.date) -> tuple[int, int]:
    return d.year, (d.month - 1) // 3 + 1


def format_q_label(year: int, q: int) -> str:
    return f"Q{q} {str(year)[-2:]}"


def fetch_yahoo_monthly_prices(ticker: str, years: int) -> tuple[dict[tuple[int, int], float], dict[str, str]]:
    range_str = f"{max(1, years + 1)}y"
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range={range_str}&interval=1mo"
    data = http_get_json(url, user_agent=DEFAULT_WEB_UA)
    result = data.get("chart", {}).get("result") or []
    if not result:
        raise RuntimeError(f"Yahoo Finance returned no chart data for {ticker}.")
    res0 = result[0]
    meta = res0.get("meta") or {}
    timestamps = res0.get("timestamp") or []
    indicators = res0.get("indicators") or {}
    adj = (indicators.get("adjclose") or [{}])[0].get("adjclose")
    close = (indicators.get("quote") or [{}])[0].get("close")
    series = adj or close or []

    q_prices: dict[tuple[int, int], float] = {}
    for ts, px in zip(timestamps, series):
        if px is None or not isinstance(px, (int, float)) or not math.isfinite(px):
            continue
        d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
        q_prices[quarter_key_from_date(d)] = float(px)

    info = {
        "name": meta.get("shortName") or meta.get("longName") or ticker.upper(),
        "currency": "$" if (meta.get("currency") or "USD").upper() == "USD" else f"{meta.get('currency')} ",
    }
    return q_prices, info


def fetch_sec_cik(ticker: str) -> tuple[str | None, str | None]:
    clean = ticker.upper().replace("-", ".")
    tickers_data = http_get_json("https://www.sec.gov/files/company_tickers.json", user_agent=DEFAULT_SEC_UA)
    for item in tickers_data.values():
        if str(item.get("ticker", "")).upper() == clean:
            return str(item["cik_str"]).zfill(10), str(item.get("title") or clean)
    return None, None


def extract_sec_quarterly_series(facts: dict[str, Any], tag_candidates: list[str]) -> dict[tuple[int, int], tuple[float, str]]:
    """Extract single-quarter values (converting FY annual 10-K totals to Q4 when needed)."""
    us_gaap = facts.get("facts", {}).get("us-gaap", {})
    raw_items: list[dict[str, Any]] = []

    for tag in tag_candidates:
        node = us_gaap.get(tag)
        if not node:
            continue
        units = node.get("units", {})
        unit_vals = units.get("USD") or units.get("USD/shares") or (next(iter(units.values())) if units else [])
        if unit_vals:
            raw_items = unit_vals
            break

    if not raw_items:
        return {}

    q_vals: dict[tuple[int, int], tuple[float, str]] = {}
    fy_vals: dict[int, tuple[float, dt.date, str]] = {}

    # Sort so latest amended/filed reports take precedence cleanly if duplicate end dates exist
    for entry in raw_items:
        form = str(entry.get("form") or "")
        if form not in {"10-Q", "10-K", "10-Q/A", "10-K/A"}:
            continue
        start_s = entry.get("start")
        end_s = entry.get("end")
        val = entry.get("val")
        if not start_s or not end_s or val is None:
            continue
        d_start = dt.date.fromisoformat(start_s)
        d_end = dt.date.fromisoformat(end_s)
        days = (d_end - d_start).days
        qk = quarter_key_from_date(d_end)
        fy_lbl = f"FY{str(entry.get('fy') or d_end.year)[-2:]} {entry.get('fp') or f'Q{qk[1]}'}"

        if 70 <= days <= 110:
            q_vals[qk] = (float(val), fy_lbl)
        elif 340 <= days <= 385 and entry.get("fp") == "FY":
            fy_year = int(entry.get("fy") or d_end.year)
            fy_vals[fy_year] = (float(val), d_end, f"FY{str(fy_year)[-2:]} Q4")

    # Derive standalone Q4 where 10-K only reported full FY total: Q4 = FY - (prior 3 quarters)
    all_qkeys = sorted(q_vals.keys())
    for fy_year, (fy_total, d_end, fy_lbl) in fy_vals.items():
        q4_key = quarter_key_from_date(d_end)
        if q4_key in q_vals:
            continue
        # Find up to 3 preceding quarter keys within ~290 days before d_end
        prior_sum = 0.0
        prior_hits = 0
        for qk in all_qkeys:
            approx_end = dt.date(qk[0], qk[1] * 3, 28)
            diff_days = (d_end - approx_end).days
            if 55 <= diff_days <= 300:
                prior_sum += q_vals[qk][0]
                prior_hits += 1
        if prior_hits == 3:
            q_vals[q4_key] = (fy_total - prior_sum, fy_lbl)

    return q_vals


def fetch_via_sec_and_yahoo(ticker: str, metric: str, years: int) -> tuple[list[dict[str, Any]], dict[str, str]]:
    q_prices, info = fetch_yahoo_monthly_prices(ticker, years)
    cik, sec_title = fetch_sec_cik(ticker)
    if not cik:
        raise RuntimeError(
            f"SEC EDGAR CIK not found for '{ticker}'. Install `yfinance` for non-US tickers, or provide CSV/JSON manually."
        )
    if sec_title and info["name"] == ticker.upper():
        info["name"] = sec_title.title()

    facts = http_get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", user_agent=DEFAULT_SEC_UA)
    preset = METRIC_PRESETS[metric]

    if preset["kind"] == "percent":
        num_p = METRIC_PRESETS[preset["numerator"]]
        den_p = METRIC_PRESETS[preset["denominator"]]
        s_num = extract_sec_quarterly_series(facts, num_p["sec_tags"])
        s_den = extract_sec_quarterly_series(facts, den_p["sec_tags"])
        merged: dict[tuple[int, int], tuple[float, str]] = {}
        for qk, (nv, fy_lbl) in s_num.items():
            dv = s_den.get(qk, (None, ""))[0]
            if dv and abs(dv) > 1e-6:
                merged[qk] = (nv / dv * 100.0, fy_lbl)
    elif preset["kind"] == "derived_fcf":
        s_ocf = extract_sec_quarterly_series(facts, preset["sec_ocf_tags"])
        s_capex = extract_sec_quarterly_series(facts, preset["sec_capex_tags"])
        merged = {}
        for qk, (ocf, fy_lbl) in s_ocf.items():
            cap = s_capex.get(qk, (0.0, ""))[0]
            merged[qk] = (ocf - abs(cap), fy_lbl)
    else:
        raw_s = extract_sec_quarterly_series(facts, preset["sec_tags"])
        merged = {
            qk: (abs(v) if preset["kind"] == "currency_abs" else v, fy_lbl)
            for qk, (v, fy_lbl) in raw_s.items()
        }

    cutoff = dt.date.today() - dt.timedelta(days=366 * years)
    rows: list[dict[str, Any]] = []
    for qk in sorted(merged.keys()):
        if dt.date(qk[0], qk[1] * 3, 28) < cutoff:
            continue
        px = q_prices.get(qk)
        if px is None:
            continue
        val, fy_lbl = merged[qk]
        rows.append({
            "label": format_q_label(qk[0], qk[1]),
            "fiscal": fy_lbl,
            "metric": val,
            "price": px,
            "est": False,
        })
    return rows, info


def fetch_via_yfinance(ticker: str, metric: str, years: int) -> tuple[list[dict[str, Any]], dict[str, str]]:
    import yfinance as yf  # type: ignore

    tk = yf.Ticker(ticker)
    hist = tk.history(period=f"{max(1, years + 1)}y", interval="1mo", auto_adjust=True)
    if hist is None or hist.empty:
        raise RuntimeError(f"yfinance returned no price history for {ticker}.")

    q_prices: dict[tuple[int, int], float] = {}
    for ts_idx, row in hist.iterrows():
        px = row.get("Close")
        if px is None or not math.isfinite(float(px)):
            continue
        q_prices[quarter_key_from_date(ts_idx.date())] = float(px)

    inc = tk.quarterly_income_stmt
    cf = tk.quarterly_cashflow
    preset = METRIC_PRESETS[metric]

    def pick_row(df: Any, candidates: list[str]) -> dict[tuple[int, int], float]:
        if df is None or df.empty:
            return {}
        for key in candidates:
            if key in df.index:
                out: dict[tuple[int, int], float] = {}
                for col, val in df.loc[key].items():
                    if val is not None and math.isfinite(float(val)):
                        out[quarter_key_from_date(col.date())] = float(val)
                return out
        return {}

    if preset["kind"] == "percent":
        s_num = pick_row(inc, METRIC_PRESETS[preset["numerator"]]["yf_keys"])
        s_den = pick_row(inc, METRIC_PRESETS[preset["denominator"]]["yf_keys"])
        series = {
            qk: (s_num[qk] / s_den[qk] * 100.0)
            for qk in s_num
            if qk in s_den and abs(s_den[qk]) > 1e-6
        }
    elif preset["kind"] == "derived_fcf":
        series = pick_row(cf, preset["yf_keys"])
        if not series:
            ocf = pick_row(cf, preset["yf_ocf_keys"])
            cap = pick_row(cf, preset["yf_capex_keys"])
            series = {qk: ocf[qk] - abs(cap.get(qk, 0.0)) for qk in ocf}
    else:
        src = inc if metric != "capex" else cf
        series = pick_row(src, preset["yf_keys"])
        if preset["kind"] == "currency_abs":
            series = {qk: abs(v) for qk, v in series.items()}

    info_obj = getattr(tk, "info", {}) or {}
    curr = (info_obj.get("currency") or "USD").upper()
    info = {
        "name": info_obj.get("shortName") or info_obj.get("longName") or ticker.upper(),
        "currency": "$" if curr == "USD" else ("HK$" if curr == "HKD" else ("¥" if curr == "CNY" else f"{curr} ")),
    }

    cutoff = dt.date.today() - dt.timedelta(days=366 * years)
    rows: list[dict[str, Any]] = []
    for qk in sorted(series.keys()):
        if dt.date(qk[0], qk[1] * 3, 28) < cutoff:
            continue
        px = q_prices.get(qk)
        if px is None:
            continue
        lbl = format_q_label(qk[0], qk[1])
        rows.append({"label": lbl, "fiscal": lbl, "metric": series[qk], "price": px, "est": False})
    return rows, info


def scale_and_build_config(
    rows: list[dict[str, Any]],
    info: dict[str, str],
    ticker: str,
    metric: str,
    lang: str,
) -> dict[str, Any]:
    preset = METRIC_PRESETS[metric]
    kind = preset["kind"]
    currency = info.get("currency", "$")

    if kind == "percent":
        divisor, prefix, suffix, decimals = 1.0, "", "%", 1
    elif kind == "per_share":
        divisor, prefix, suffix, decimals = 1.0, currency, "", 2
    else:
        max_abs = max((abs(r["metric"]) for r in rows), default=0.0)
        if max_abs >= 1e9:
            divisor, prefix, suffix, decimals = 1e9, currency, "B", 2
        elif max_abs >= 1e6:
            divisor, prefix, suffix, decimals = 1e6, currency, "M", 1
        else:
            divisor, prefix, suffix, decimals = 1.0, currency, "", 2

    scaled_points = []
    for r in rows:
        scaled_points.append({
            "label": r["label"],
            "fiscal": r["fiscal"],
            "metric": round(r["metric"] / divisor, 4),
            "price": round(r["price"], 2),
            "est": False,
        })

    label = preset["en_label"] if lang == "en" else preset["zh_label"]
    return {
        "lang": lang,
        "company": {
            "name": info.get("name") or ticker.upper(),
            "ticker": ticker.upper(),
            "accentColor": "#22ff88",
        },
        "financialMetric": {
            "title": preset["title"],
            "label": label,
            "slug": metric,
            "prefix": prefix,
            "suffix": suffix,
            "decimals": decimals,
        },
        "priceMetric": {
            "title": "Stock Price",
            "label": "Price" if lang == "en" else "股价",
            "tooltipLabel": "Price" if lang == "en" else "股价 (复权)",
            "currency": currency,
            "decimals": 2,
        },
        "secondaryMetric": {"enabled": False},
        "cycles": "auto",
        "points": scaled_points,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch quarterly stock price & financial metric JSON config.")
    parser.add_argument("--ticker", required=True, help="Ticker symbol (e.g. AAPL, MSFT, NVDA, TSLA)")
    parser.add_argument("--metric", default="revenue", choices=sorted(METRIC_PRESETS.keys()), help="Financial metric preset")
    parser.add_argument("--years", type=int, default=8, help="Lookback years (default: 8)")
    parser.add_argument("--lang", default="zh", choices=["zh", "en"], help="Output UI language")
    parser.add_argument("--output", type=Path, required=True, help="Output JSON config path")
    args = parser.parse_args()

    rows: list[dict[str, Any]] = []
    info: dict[str, str] = {"name": args.ticker.upper(), "currency": "$"}
    source = ""

    try:
        import yfinance  # noqa: F401
        rows, info = fetch_via_yfinance(args.ticker, args.metric, args.years)
        source = "yfinance"
    except ImportError:
        rows, info = fetch_via_sec_and_yahoo(args.ticker, args.metric, args.years)
        source = "sec-edgar+yahoo-chart"
    except Exception as yf_err:
        print(f"[warn] yfinance failed ({yf_err}); falling back to SEC EDGAR + Yahoo Chart...")
        rows, info = fetch_via_sec_and_yahoo(args.ticker, args.metric, args.years)
        source = "sec-edgar+yahoo-chart"

    # yfinance quarterly statements typically cap around 5 quarters; enrich US tickers via SEC EDGAR for longer lookbacks
    if source == "yfinance" and args.years >= 3 and len(rows) < 8:
        try:
            sec_rows, sec_info = fetch_via_sec_and_yahoo(args.ticker, args.metric, args.years)
            if len(sec_rows) > len(rows):
                rows = sec_rows
                if not info.get("name") or info["name"] == args.ticker.upper():
                    info["name"] = sec_info.get("name") or info["name"]
                source = "sec-edgar+yahoo-chart"
        except Exception:
            pass

    if len(rows) < 2:
        raise SystemExit(
            f"Fetched only {len(rows)} overlapping quarter(s) for {args.ticker} ({args.metric}). "
            "Check ticker symbol or supply data via JSON/CSV."
        )

    cfg = scale_and_build_config(rows, info, args.ticker, args.metric, args.lang)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Fetched {len(rows)} quarters for {args.ticker.upper()} ({args.metric}) via {source} -> {args.output}")


if __name__ == "__main__":
    main()
