#!/usr/bin/env python3
"""
Unified one-command entrypoint for Stock Financial Cinema:
  1) Fetch quarterly stock prices + financial metrics (or load --config / --csv)
  2) Auto-detect bull/bear cycles & generate self-contained HTML dashboard
  3) Validate generated HTML structure & run `node --check` internally (if Node exists)
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_dashboard as bd
import fetch_stock_data as fsd


def validate_output_html(html_path: Path) -> str:
    """Verify generated HTML structure and check inline JS syntax if Node is installed."""
    text = html_path.read_text(encoding="utf-8")
    stripped = text.strip()
    if not stripped.startswith("<!DOCTYPE html>") or not stripped.endswith("</html>"):
        raise RuntimeError(f"Generated HTML missing valid document bounds: {html_path}")
    if "const DASHBOARD_CONFIG =" not in text:
        raise RuntimeError(f"Generated HTML missing DASHBOARD_CONFIG: {html_path}")

    s_idx = text.rfind("<script>")
    e_idx = text.rfind("</script>")
    if s_idx < 0 or e_idx <= s_idx:
        raise RuntimeError(f"Missing inline <script> block in {html_path}")
    js_body = text[s_idx + 8 : e_idx]

    node_bin = shutil.which("node")
    if not node_bin:
        return "SKIPPED(no-node)"

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".js", delete=False) as tf:
        tf.write(js_body)
        tmp_path = Path(tf.name)
    try:
        proc = subprocess.run([node_bin, "--check", str(tmp_path)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"JavaScript syntax check failed:\n{proc.stderr or proc.stdout}")
        return "PASS"
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    skill_root = SCRIPTS_DIR.parent
    default_template = skill_root / "templates" / "dashboard.template.html"

    parser = argparse.ArgumentParser(
        description="One-command generator: fetch/load data, build interactive dashboard HTML, and verify JS."
    )
    parser.add_argument("--config", type=Path, help="Existing JSON config path")
    parser.add_argument("--csv", type=Path, help="Optional CSV data path (label,fiscal,metric,price,sec,est,milestone)")
    parser.add_argument("--ticker", help="Ticker symbol (auto-fetches data when --config/--csv not provided)")
    parser.add_argument(
        "--metric",
        default="revenue",
        choices=sorted(fsd.METRIC_PRESETS.keys()),
        help="Financial metric preset for auto-fetch (default: revenue)",
    )
    parser.add_argument("--years", type=int, default=8, help="Lookback years for auto-fetch (default: 8)")
    parser.add_argument("--lang", choices=["zh", "en"], help="Dashboard UI language (default: zh)")
    parser.add_argument("--save-json", type=Path, help="Optional path to also save fetched/resolved JSON config")
    parser.add_argument("--output", type=Path, required=True, help="Output standalone HTML path")
    parser.add_argument("--template", type=Path, default=default_template, help="HTML template path")

    # Optional build overrides
    parser.add_argument("--title", help="Custom HTML page <title>")
    parser.add_argument("--company", help="Company display name")
    parser.add_argument("--metric-title", help="Header pill metric title")
    parser.add_argument("--metric-label", help="Tooltip/telemetry metric label")
    parser.add_argument("--metric-prefix", help="Metric value prefix (e.g. $, ¥, or empty)")
    parser.add_argument("--metric-suffix", help="Metric value suffix (e.g. B, M, %)")
    parser.add_argument("--metric-decimals", type=int, help="Metric formatting decimal precision")
    parser.add_argument("--sec-label", help="Enable optional secondary line metric with this label")
    parser.add_argument("--cycle-threshold", type=float, default=0.25, help="ZigZag bull/bear threshold (default: 0.25)")
    args = parser.parse_args()

    if not args.config and not args.csv and not args.ticker:
        parser.error("Provide --ticker (auto-fetch), --config <json>, or --csv <csv>.")

    cfg: dict[str, Any] = {}
    source = "local-config"

    if args.config:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        source = f"json:{args.config.name}"
    if args.csv:
        cfg["points"] = bd.load_csv_points(args.csv)
        source = f"csv:{args.csv.name}"
    if not args.config and not args.csv and args.ticker:
        fetch_lang = args.lang or "zh"
        cfg, fetch_src = fsd.fetch_stock_config(args.ticker, args.metric, args.years, fetch_lang)
        source = fetch_src

    cfg = bd.apply_cli_overrides(cfg, args)

    if args.save_json:
        args.save_json.parent.mkdir(parents=True, exist_ok=True)
        args.save_json.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    bd.build_html(cfg, args.template, args.output)
    js_status = validate_output_html(args.output)

    pts = cfg["points"]
    span = f"{pts[0]['label']}..{pts[-1]['label']}" if pts else "empty"
    print(
        f"[OK] Generated {args.output} | source={source} | ticker={cfg['company']['ticker']} | "
        f"points={len(pts)} | cycles={len(cfg['cycles'])} | span={span} | "
        f"js_check={js_status} | size={args.output.stat().st_size:,} bytes"
    )


if __name__ == "__main__":
    main()
