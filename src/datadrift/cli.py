from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .baseline import compare, load_baseline, save_baseline
from .checks.duplicates import check_duplicate_rate
from .checks.nulls import check_null_rates
from .checks.outliers import check_outliers
from .checks.schema import check_schema
from .config import DEFAULT_BASELINE_PATH, DEFAULT_OUTPUT_DIR, Config, load_config
from .exceptions import DataDriftError
from .loader import CSVDataSource, DataSource, SQLiteDataSource
from .models import Finding, ScanReport, Severity
from .profiler import profile as profile_df
from .reports.html_report import render_html
from .reports.json_report import to_json
from .notify import notify_webhook

EXIT_OK = 0
EXIT_WARNING = 1
EXIT_CRITICAL = 2
EXIT_ERROR = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="datadrift",
        description="Catch silent data changes: profile CSVs, save baselines, detect drift.",
    )
    parser.add_argument("--version", action="version", version=f"datadrift {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Profile a CSV and run standalone quality checks.")
    scan.add_argument("input_path", help="CSV file (or SQLite db with --table)")
    scan.add_argument("--table", help="Read this table from a SQLite database instead of a CSV.")
    scan.add_argument("--config", help="Path to datadrift.toml (default: ./datadrift.toml if present).")
    _add_output_args(scan)
    scan.add_argument("--null-warn", type=float, default=None, help="default: 0.05")
    scan.add_argument("--null-critical", type=float, default=None, help="default: 0.20")
    scan.add_argument("--duplicate-warn", type=float, default=None, help="default: 0.01")
    scan.add_argument("--duplicate-critical", type=float, default=None, help="default: 0.05")
    scan.add_argument("--outlier-iqr-multiplier", type=float, default=None, help="default: 1.5")
    scan.add_argument("--outlier-rate-warn", type=float, default=None, help="default: 0.02")
    scan.add_argument("--fail-on", choices=["warning", "critical", "none"], default="none")

    baseline = sub.add_parser("baseline", help="Profile a CSV and save it as the baseline.")
    baseline.add_argument("input_path", help="CSV file (or SQLite db with --table)")
    baseline.add_argument("--table", help="Read this table from a SQLite database instead of a CSV.")
    baseline.add_argument("--config", help="Path to datadrift.toml (default: ./datadrift.toml if present).")
    baseline.add_argument("--baseline-path", default=DEFAULT_BASELINE_PATH)
    _add_output_args(baseline)
    baseline.add_argument("--force", action="store_true",
                          help="Overwrite an existing baseline.")

    check = sub.add_parser("check", help="Profile a CSV and compare it against the baseline.")
    check.add_argument("input_path", help="CSV file (or SQLite db with --table)")
    check.add_argument("--table", help="Read this table from a SQLite database instead of a CSV.")
    check.add_argument("--config", help="Path to datadrift.toml (default: ./datadrift.toml if present).")
    check.add_argument("--webhook-url", help="POST a JSON summary here when the check produces findings.")
    check.add_argument("--baseline-path", default=DEFAULT_BASELINE_PATH)
    _add_output_args(check)
    check.add_argument("--null-drift-threshold", type=float, default=None, help="default: 0.10")
    check.add_argument("--row-count-drift-threshold", type=float, default=None, help="default: 0.20")
    check.add_argument("--duplicate-drift-threshold", type=float, default=None, help="default: 0.05")
    check.add_argument("--outlier-rate-drift-threshold", type=float, default=None, help="default: 0.03")
    check.add_argument("--outlier-iqr-multiplier", type=float, default=None, help="default: 1.5")
    check.add_argument("--fail-on", choices=["warning", "critical", "none"], default="critical")

    return parser


def _add_output_args(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)


def _make_source(args: argparse.Namespace) -> DataSource:
    if getattr(args, "table", None):
        return SQLiteDataSource(args.input_path, args.table)
    return CSVDataSource(args.input_path)


def _resolve_config(args: argparse.Namespace) -> Config:
    """Defaults < datadrift.toml < explicit CLI flags."""
    config = load_config(getattr(args, "config", None))
    for attr in vars(config.thresholds):
        arg_val = getattr(args, attr, None)
        if arg_val is not None:
            setattr(config.thresholds, attr, arg_val)
    return config


def _load_frame(args: argparse.Namespace, config: Config):
    source = _make_source(args)
    df = source.load()
    dropped = [c for c in config.ignore_columns if c in df.columns]
    if dropped:
        df = df.drop(columns=dropped)
    return df, source


def _write_reports(report, output_dir: str, stem: str) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{stem}.json").write_text(to_json(report))
    (out / f"{stem}.html").write_text(render_html(report))
    return out


def _exit_code(findings: List[Finding], fail_on: str) -> int:
    if fail_on == "none":
        return EXIT_OK
    worst = max((f.severity.rank for f in findings), default=0)
    if worst >= Severity.CRITICAL.rank:
        return EXIT_CRITICAL
    if worst >= Severity.WARNING.rank and fail_on == "warning":
        return EXIT_WARNING
    return EXIT_OK


def _print_summary(findings: List[Finding], header: str) -> None:
    print(header)
    if not findings:
        print("  no findings — clean.")
        return
    for f in sorted(findings, key=lambda f: -f.severity.rank):
        col = f" [{f.column}]" if f.column else ""
        # Collapse whitespace: column names from a quoted CSV header can
        # contain newlines that would forge extra summary lines.
        message = " ".join(f.message.split())
        print(f"  {f.severity.value.upper():8s} {f.check}{col}: {message}")


def cmd_scan(args: argparse.Namespace) -> int:
    config = _resolve_config(args)
    cfg = config.thresholds
    df, source = _load_frame(args, config)
    prof = profile_df(df, source.describe(), iqr_multiplier=cfg.outlier_iqr_multiplier)
    findings: List[Finding] = []
    findings.extend(check_schema(prof, cfg))
    findings.extend(check_null_rates(prof, cfg))
    findings.extend(check_duplicate_rate(prof, cfg))
    findings.extend(check_outliers(prof, cfg))
    report = ScanReport(source=prof.source, profile=prof, findings=findings)
    out = _write_reports(report, args.output_dir, "report")
    _print_summary(findings, f"datadrift scan: {args.input_path}")
    print(f"  reports written to {out}/report.json and {out}/report.html")
    return _exit_code(findings, args.fail_on)


def cmd_baseline(args: argparse.Namespace) -> int:
    config = _resolve_config(args)
    cfg = config.thresholds
    df, source = _load_frame(args, config)
    prof = profile_df(df, source.describe(), iqr_multiplier=cfg.outlier_iqr_multiplier)
    save_baseline(prof, args.baseline_path, force=args.force)
    report = ScanReport(source=prof.source, profile=prof, findings=[])
    out = _write_reports(report, args.output_dir, "profile")
    print(f"datadrift baseline: saved profile of {args.input_path} "
          f"({prof.row_count} rows, {len(prof.columns)} columns) to {args.baseline_path}")
    print(f"  profile written to {out}/profile.json and {out}/profile.html")
    return EXIT_OK


def cmd_check(args: argparse.Namespace) -> int:
    config = _resolve_config(args)
    cfg = config.thresholds
    df, source = _load_frame(args, config)
    current = profile_df(df, source.describe(), iqr_multiplier=cfg.outlier_iqr_multiplier)
    baseline_profile, created_at = load_baseline(args.baseline_path)
    report = compare(baseline_profile, current, cfg,
                     baseline_path=args.baseline_path,
                     baseline_created_at=created_at)
    out = _write_reports(report, args.output_dir, "report")
    _print_summary(report.findings, f"datadrift check: {args.input_path} vs {args.baseline_path}")
    print(f"  reports written to {out}/report.json and {out}/report.html")
    if args.webhook_url and report.findings:
        notify_webhook(args.webhook_url, report)
    return _exit_code(report.findings, args.fail_on)


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {"scan": cmd_scan, "baseline": cmd_baseline, "check": cmd_check}
    try:
        return handlers[args.command](args)
    except DataDriftError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except Exception as exc:
        # Any crash must exit 3, never Python's default 1 — CI gates read
        # exit 1 as "warning-level findings" per the documented contract.
        print(f"error: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
