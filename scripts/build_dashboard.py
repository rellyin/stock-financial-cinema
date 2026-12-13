#!/usr/bin/env python3
"""
Build a self-contained, 60FPS interactive financial visualization + 1080P MP4/WebM
cinema video export HTML page from a JSON config or CSV dataset.

Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
from pathlib import Path
from typing import Any


def parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in {"1", "true", "yes", "y", "e"}


def parse_num(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in {"na", "n/a", "null", "none", "-"}:
        return None
    try:
        num = float(s)
        return num if math.isfinite(num) else None
    except ValueError:
        return None


def load_csv_points(csv_path: Path) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            norm = {k.strip().lower(): v for k, v in row.items() if k is not None}
            label = (norm.get("label") or norm.get("quarter") or norm.get("date") or "").strip()
            if not label:
                continue
            metric = parse_num(norm.get("metric") if norm.get("metric") is not None else norm.get("rev"))
            if metric is None:
                continue
            price = parse_num(norm.get("price") or norm.get("close"))
            sec = parse_num(norm.get("sec") if norm.get("sec") is not None else norm.get("pe"))
            est = parse_bool(norm.get("est"))
            fiscal = (norm.get("fiscal") or label).strip()
            milestone = (norm.get("milestone") or "").strip() or None
            points.append({
                "label": label,
                "fiscal": fiscal,
                "metric": round(metric, 4),
                "price": round(price, 4) if price is not None else None,
                "sec": round(sec, 4) if sec is not None else None,
                "est": est,
                "milestone": milestone,
            })
    return points


def normalize_points(raw_points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for pt in raw_points:
        label = str(pt.get("label") or "").strip()
        if not label:
            continue
        m_val = pt.get("metric") if pt.get("metric") is not None else pt.get("rev")
        m_num = parse_num(m_val)
        if m_num is None:
            continue
        p_num = parse_num(pt.get("price"))
        s_val = pt.get("sec") if pt.get("sec") is not None else pt.get("pe")
        s_num = parse_num(s_val)
        est = bool(pt.get("est", False)) or (p_num is None)
        entry: dict[str, Any] = {
            "label": label,
            "fiscal": str(pt.get("fiscal") or label),
            "metric": round(m_num, 4),
            "price": round(p_num, 4) if p_num is not None else None,
            "sec": round(s_num, 4) if s_num is not None else None,
            "est": est,
        }
        if pt.get("milestone"):
            entry["milestone"] = str(pt["milestone"])
        normalized.append(entry)
    return normalized


def _zigzag_pivots(prices: list[float], threshold: float) -> list[tuple[int, str]]:
    """Return list of (index, 'peak' | 'trough') ZigZag pivots."""
    n = len(prices)
    if n < 2:
        return []

    pivots: list[tuple[int, str]] = []
    direction = 0  # 1 = searching peak, -1 = searching trough
    low_idx = 0
    high_idx = 0

    for i in range(1, n):
        p = prices[i]
        if direction == 0:
            if p >= prices[low_idx] * (1 + threshold):
                pivots.append((low_idx, "trough"))
                direction = 1
                high_idx = i
            elif p <= prices[high_idx] * (1 - threshold):
                pivots.append((high_idx, "peak"))
                direction = -1
                low_idx = i
            else:
                if p < prices[low_idx]:
                    low_idx = i
                if p > prices[high_idx]:
                    high_idx = i
        elif direction == 1:
            if p > prices[high_idx]:
                high_idx = i
            elif p <= prices[high_idx] * (1 - threshold):
                pivots.append((high_idx, "peak"))
                direction = -1
                low_idx = i
        else:
            if p < prices[low_idx]:
                low_idx = i
            elif p >= prices[low_idx] * (1 + threshold):
                pivots.append((low_idx, "trough"))
                direction = 1
                high_idx = i

    if direction == 1:
        pivots.append((high_idx, "peak"))
    elif direction == -1:
        pivots.append((low_idx, "trough"))
    else:
        pivots.append((0, "trough" if prices[-1] >= prices[0] else "peak"))
        pivots.append((n - 1, "peak" if prices[-1] >= prices[0] else "trough"))

    # Guarantee start and end coverage
    if pivots[0][0] != 0:
        first_kind = "trough" if pivots[0][1] == "peak" else "peak"
        pivots.insert(0, (0, first_kind))
    if pivots[-1][0] != n - 1:
        last_kind = "peak" if pivots[-1][1] == "trough" else "trough"
        if (last_kind == "peak" and prices[-1] >= prices[pivots[-1][0]]) or (
            last_kind == "trough" and prices[-1] <= prices[pivots[-1][0]]
        ):
            pivots.append((n - 1, last_kind))
        else:
            # Flip final pivot if last point continued previous move
            pivots[-1] = (n - 1, pivots[-1][1])

    # Deduplicate consecutive same-index or same-type pivots
    cleaned: list[tuple[int, str]] = []
    for idx, kind in pivots:
        if cleaned and cleaned[-1][1] == kind:
            prev_i = cleaned[-1][0]
            if (kind == "peak" and prices[idx] >= prices[prev_i]) or (
                kind == "trough" and prices[idx] <= prices[prev_i]
            ):
                cleaned[-1] = (idx, kind)
        elif cleaned and cleaned[-1][0] == idx:
            cleaned[-1] = (idx, kind)
        else:
            cleaned.append((idx, kind))
    return cleaned


def detect_cycles(
    points: list[dict[str, Any]],
    metric_label: str,
    prefix: str,
    suffix: str,
    lang: str,
    threshold: float = 0.25,
) -> list[dict[str, Any]]:
    actual = [(i, pt) for i, pt in enumerate(points) if not pt["est"] and pt["price"] is not None]
    if len(actual) < 2:
        return []

    prices = [float(pt["price"]) for _, pt in actual]
    pivots: list[tuple[int, str]] = []
    for th in [threshold, 0.15, 0.08, 0.03]:
        cand = _zigzag_pivots(prices, th)
        if len(cand) >= 3 or th == 0.03:
            pivots = cand
            break

    if len(pivots) < 2:
        return []

    cycles: list[dict[str, Any]] = []
    bull_count = 0
    bear_count = 0
    total_actual = len(actual)

    for seg_idx in range(len(pivots) - 1):
        i0, _ = pivots[seg_idx]
        i1, _ = pivots[seg_idx + 1]
        if i1 <= i0:
            continue
        q0 = actual[i0][0]
        q1 = actual[i1][0]
        p0 = float(points[q0]["price"])
        p1 = float(points[q1]["price"])
        pct_val = ((p1 - p0) / p0 * 100.0) if p0 > 0 else 0.0
        is_bull = pct_val >= 0

        if is_bull:
            bull_count += 1
            name = f"Bull Run #{bull_count}" if lang == "en" else f"牛市扩张 #{bull_count}"
        else:
            bear_count += 1
            name = f"Drawdown #{bear_count}" if lang == "en" else f"回调周期 #{bear_count}"

        m0 = points[q0]["metric"]
        m1 = points[q1]["metric"]
        fmt_m0 = f"{'-' if m0 < 0 else ''}{prefix}{abs(m0):.1f}{suffix}"
        fmt_m1 = f"{'-' if m1 < 0 else ''}{prefix}{abs(m1):.1f}{suffix}"
        pct_str = f"{'+' if pct_val >= 0 else ''}{round(pct_val)}%"

        span = f"{points[q0]['label']} – {points[q1]['label']}"
        if lang == "en":
            driver = f"Stock {'rallied' if is_bull else 'pulled back'} {pct_str}; {metric_label} moved from {fmt_m0} to {fmt_m1}"
        else:
            driver = f"股价{'上涨' if is_bull else '回撤'} {pct_str}，{metric_label}从 {fmt_m0} 演进至 {fmt_m1}"

        x_start = 0.0 if seg_idx == 0 else float(q0)
        x_end = float(q1) + (0.5 if i1 == total_actual - 1 else 0.0)

        cycles.append({
            "id": len(cycles) + 1,
            "type": "bull" if is_bull else "bear",
            "name": name,
            "span": span,
            "pct": pct_str,
            "fromPrice": round(p0, 2),
            "toPrice": round(p1, 2),
            "xStart": round(x_start, 2),
            "xEnd": round(x_end, 2),
            "qStart": q0,
            "qEnd": q1,
            "driver": driver,
        })

    # Keep bottom card strip focused (<= 8 cards if ultra-choppy)
    if len(cycles) > 8 and threshold < 0.35:
        return detect_cycles(points, metric_label, prefix, suffix, lang, threshold=0.35)
    return cycles


def build_default_ranges(points: list[dict[str, Any]], lang: str) -> list[dict[str, Any]]:
    n = len(points)
    if n == 0:
        return []
    first_lbl = points[0]["label"]
    last_lbl = f"{points[-1]['label']}{'e' if points[-1]['est'] else ''}"
    ranges = [{
        "id": "all",
        "label": f"All ({first_lbl}–{last_lbl})" if lang == "en" else f"全部 ({first_lbl}–{last_lbl})",
        "startIdx": 0,
        "endIdx": n - 1,
    }]
    if n >= 28:
        s5 = n - 20
        ranges.append({
            "id": "5y",
            "label": "Last 5Y" if lang == "en" else "近5年",
            "startIdx": s5,
            "endIdx": n - 1,
        })
    if n >= 16:
        s3 = n - 12
        ranges.append({
            "id": "3y",
            "label": "Last 3Y" if lang == "en" else "近3年",
            "startIdx": s3,
            "endIdx": n - 1,
        })
    return ranges


def default_brand_svg(ticker: str, accent: str) -> str:
    safe_ticker = html.escape((ticker or "EQ")[:4].upper())
    safe_accent = html.escape(accent or "#22ff88")
    font_size = "15" if len(safe_ticker) <= 3 else "12"
    return (
        f'<svg width="46" height="34" viewBox="0 0 64 46" fill="none" '
        f'xmlns="http://www.w3.org/2000/svg" aria-label="{safe_ticker} Badge">'
        f'<rect x="2" y="2" width="60" height="42" rx="10" fill="rgba(255,255,255,0.05)" '
        f'stroke="{safe_accent}" stroke-width="2.2"/>'
        f'<text x="32" y="24" text-anchor="middle" dominant-baseline="central" '
        f'fill="{safe_accent}" font-family="JetBrains Mono, monospace" font-weight="800" '
        f'font-size="{font_size}">{safe_ticker}</text>'
        f'</svg>'
    )


def apply_cli_overrides(cfg: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    if args.lang:
        cfg["lang"] = args.lang
    lang = cfg.get("lang", "zh")

    company = cfg.setdefault("company", {})
    if args.ticker:
        company["ticker"] = args.ticker.upper()
    if args.company:
        company["name"] = args.company
    company.setdefault("ticker", "STOCK")
    company.setdefault("name", company["ticker"])
    company.setdefault("accentColor", "#22ff88")

    fin = cfg.setdefault("financialMetric", {})
    if args.metric_title:
        fin["title"] = args.metric_title
    if args.metric_label:
        fin["label"] = args.metric_label
    if args.metric_prefix is not None:
        fin["prefix"] = args.metric_prefix
    if args.metric_suffix is not None:
        fin["suffix"] = args.metric_suffix
    if args.metric_decimals is not None:
        fin["decimals"] = args.metric_decimals

    fin.setdefault("title", fin.get("label") or ("Revenue" if lang == "en" else "核心财务指标"))
    fin.setdefault("label", fin["title"])
    fin.setdefault("slug", fin["title"].replace(" ", "_"))
    fin.setdefault("prefix", "$")
    fin.setdefault("suffix", "B")
    fin.setdefault("decimals", 1)
    fin.setdefault("tooltipDecimals", min(2, int(fin["decimals"]) + 1 if int(fin["decimals"]) == 0 else int(fin["decimals"])))

    price_cfg = cfg.setdefault("priceMetric", {})
    price_cfg.setdefault("title", "Stock Price")
    price_cfg.setdefault("label", "Price" if lang == "en" else "股价")
    price_cfg.setdefault("tooltipLabel", "Price" if lang == "en" else "股价 (复权)")
    price_cfg.setdefault("currency", "$")
    price_cfg.setdefault("decimals", 2)

    sec_cfg = cfg.setdefault("secondaryMetric", {"enabled": False})
    if args.sec_label:
        sec_cfg["enabled"] = True
        sec_cfg["label"] = args.sec_label
        sec_cfg.setdefault("title", args.sec_label)
        sec_cfg.setdefault("buttonLabel", args.sec_label)
        sec_cfg.setdefault("legendLabel", args.sec_label)
        sec_cfg.setdefault("tooltipLabel", args.sec_label)
        sec_cfg.setdefault("prefix", "")
        sec_cfg.setdefault("suffix", "x")
        sec_cfg.setdefault("decimals", 1)

    company.setdefault(
        "subtitle",
        f"{fin['label']} & Bull/Bear Cycles" if lang == "en" else f"{fin['label']}与股价牛熊周期走势",
    )

    points = normalize_points(cfg.get("points", []))
    actual_count = sum(1 for pt in points if not pt["est"] and pt["price"] is not None)
    if actual_count < 2:
        raise ValueError(f"Need at least 2 actual data points with numeric price; got {actual_count}.")
    cfg["points"] = points

    if not cfg.get("cycles") or cfg.get("cycles") == "auto":
        cfg["cycles"] = detect_cycles(
            points,
            metric_label=fin["label"],
            prefix=fin["prefix"],
            suffix=fin["suffix"],
            lang=lang,
            threshold=args.cycle_threshold,
        )

    if not cfg.get("ranges"):
        cfg["ranges"] = build_default_ranges(points, lang)

    if any(pt["est"] for pt in points) and not cfg.get("forecast"):
        first_est = next(pt for pt in points if pt["est"])
        last_est = points[-1]
        m0 = f"{'-' if first_est['metric'] < 0 else ''}{fin['prefix']}{abs(first_est['metric']):.{fin['decimals']}f}{fin['suffix']}"
        m1 = f"{'-' if last_est['metric'] < 0 else ''}{fin['prefix']}{abs(last_est['metric']):.{fin['decimals']}f}{fin['suffix']}"
        cfg["forecast"] = {
            "title": (
                f"{first_est['label']} – {last_est['label']}(e) Consensus Forecast"
                if lang == "en"
                else f"🚀 {first_est['label']} – {last_est['label']}(e) 华尔街预期展望"
            ),
            "description": (
                f"Consensus expects {fin['label']} to move from {m0} to {m1}"
                if lang == "en"
                else f"市场一致预期 {fin['label']} 将从 {m0} 演进至 {m1}"
            ),
        }

    if args.title:
        cfg["pageTitle"] = args.title
    else:
        cfg.setdefault(
            "pageTitle",
            f"{company['name']} ({company['ticker']}) {fin['label']} & Stock Cycle Cinema"
            if lang == "en"
            else f"{company['name']} ({company['ticker']}) {fin['label']}与股价牛熊周期动态看板",
        )
    return cfg


def build_html(cfg: dict[str, Any], template_path: Path, output_path: Path) -> None:
    template = template_path.read_text(encoding="utf-8")
    company = cfg["company"]
    lang = cfg.get("lang", "zh")
    html_lang = "en" if lang == "en" else "zh-CN"
    logo_svg = company.get("logoSvg") or default_brand_svg(company.get("ticker", "EQ"), company.get("accentColor", "#22ff88"))

    # Keep JSON safely embeddable inside <script> without altering template structure
    cfg_for_embed = dict(cfg)
    cfg_for_embed.pop("pageTitle", None)
    json_str = json.dumps(cfg_for_embed, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    rendered = (
        template.replace("__HTML_LANG__", html.escape(html_lang))
        .replace("__PAGE_TITLE__", html.escape(cfg["pageTitle"]))
        .replace("__ACCENT_COLOR__", html.escape(company.get("accentColor", "#22ff88")))
        .replace("__BRAND_LOGO_SVG__", logo_svg)
        .replace("__DASHBOARD_CONFIG_JSON__", json_str)
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")


def main() -> None:
    skill_root = Path(__file__).resolve().parent.parent
    default_template = skill_root / "templates" / "dashboard.template.html"

    parser = argparse.ArgumentParser(description="Build interactive stock vs. financial metric cinema dashboard HTML.")
    parser.add_argument("--config", type=Path, help="Input JSON config path")
    parser.add_argument("--csv", type=Path, help="Optional CSV data path (label,fiscal,metric,price,sec,est,milestone)")
    parser.add_argument("--output", type=Path, required=True, help="Output standalone HTML path")
    parser.add_argument("--template", type=Path, default=default_template, help="HTML template path")
    parser.add_argument("--title", help="Custom HTML page <title>")
    parser.add_argument("--ticker", help="Ticker symbol (e.g. NVDA, AAPL, MSFT)")
    parser.add_argument("--company", help="Company display name")
    parser.add_argument("--metric-title", help="Header pill metric title (e.g. Revenue, Free Cash Flow)")
    parser.add_argument("--metric-label", help="Tooltip/telemetry metric label")
    parser.add_argument("--metric-prefix", help="Metric value prefix (e.g. $, ¥, or empty)")
    parser.add_argument("--metric-suffix", help="Metric value suffix (e.g. B, M, %)")
    parser.add_argument("--metric-decimals", type=int, help="Metric formatting decimal precision")
    parser.add_argument("--sec-label", help="Enable optional secondary line metric with this label (e.g. Forward P/E)")
    parser.add_argument("--lang", choices=["zh", "en"], help="Dashboard UI language")
    parser.add_argument("--cycle-threshold", type=float, default=0.25, help="ZigZag bull/bear threshold (default 0.25 = 25%%)")
    args = parser.parse_args()

    if not args.config and not args.csv:
        parser.error("Either --config or --csv must be provided.")

    cfg: dict[str, Any] = {}
    if args.config:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if args.csv:
        cfg["points"] = load_csv_points(args.csv)

    cfg = apply_cli_overrides(cfg, args)
    build_html(cfg, args.template, args.output)

    print(
        f"[OK] Built {args.output} | ticker={cfg['company']['ticker']} | "
        f"points={len(cfg['points'])} | cycles={len(cfg['cycles'])} | "
        f"size={args.output.stat().st_size:,} bytes"
    )


if __name__ == "__main__":
    main()
