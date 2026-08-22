"""Unified command-line orchestration for Agile Velocity Forecaster."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import sys
from typing import Any, Sequence

import pandas as pd

from data.generate_jira_sprints import OUTPUT_PATH, generate_sprint_data
from engine.monte_carlo_simulator import MonteCarloReleaseSimulator
from engine.prd_generator import ExecutivePRDSynthesizer
from engine.rice_prioritizer import RICEPrioritizationEngine
from engine.velocity_engine import SprintVelocityEngine


DEFAULT_OUTPUT = Path("mock_cache/demo_agile_cache.json")
DEFAULT_PRD_OUTPUT = Path("mock_cache/executive_prd.md")
DEFAULT_FEATURES: list[dict[str, object]] = [
    {"feature_id": "FEAT-101", "title": "Churn risk alerts", "reach": 18000, "impact": 3.0, "confidence": 0.8, "effort_story_points": 8, "strategic_theme": "Retention"},
    {"feature_id": "FEAT-102", "title": "Usage-based billing", "reach": 12000, "impact": 3.0, "confidence": 0.8, "effort_story_points": 13, "strategic_theme": "Monetization"},
    {"feature_id": "FEAT-103", "title": "SSO provisioning", "reach": 9000, "impact": 2.0, "confidence": 1.0, "effort_story_points": 8, "strategic_theme": "UX"},
    {"feature_id": "FEAT-104", "title": "Query performance remediation", "reach": 16000, "impact": 2.0, "confidence": 0.8, "effort_story_points": 13, "strategic_theme": "Tech Debt"},
    {"feature_id": "FEAT-105", "title": "In-app release notes", "reach": 24000, "impact": 0.5, "confidence": 0.8, "effort_story_points": 3, "strategic_theme": "UX"},
    {"feature_id": "FEAT-106", "title": "Revenue analytics export", "reach": 7000, "impact": 2.0, "confidence": 0.5, "effort_story_points": 8, "strategic_theme": "Monetization"},
    {"feature_id": "FEAT-107", "title": "Accessibility contrast audit", "reach": 5000, "impact": 1.0, "confidence": 1.0, "effort_story_points": 5, "strategic_theme": "UX"},
    {"feature_id": "FEAT-108", "title": "Legacy service rewrite", "reach": 6000, "impact": 1.0, "confidence": 0.5, "effort_story_points": 21, "strategic_theme": "Tech Debt"},
    {"feature_id": "FEAT-109", "title": "Referral programme", "reach": 11000, "impact": 2.0, "confidence": 0.5, "effort_story_points": 13, "strategic_theme": "Retention"},
    {"feature_id": "FEAT-110", "title": "Admin bulk actions", "reach": 8000, "impact": 1.0, "confidence": 0.8, "effort_story_points": 5, "strategic_theme": "UX"},
]


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser with release-planning defaults."""
    parser = argparse.ArgumentParser(description="Run Agile Velocity Forecaster end-to-end.")
    parser.add_argument("-c", "--csv", type=Path, default=OUTPUT_PATH, help="Historical Jira/Linear CSV export")
    parser.add_argument("-b", "--backlog", type=float, default=200, help="Remaining backlog in story points")
    parser.add_argument("-n", "--trials", type=int, default=10_000, help="Monte Carlo trial count")
    parser.add_argument(
        "-d", "--target-date", default=(date.today() + timedelta(weeks=8)).isoformat(),
        help="Target release date in YYYY-MM-DD format (defaults to eight weeks from today)",
    )
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="JSON intelligence-payload destination")
    parser.add_argument(
        "--save-prd", nargs="?", const=DEFAULT_PRD_OUTPUT, type=Path,
        help="Optionally save PRD Markdown; omit a path to use mock_cache/executive_prd.md",
    )
    return parser


def _interactive_arguments(parser: argparse.ArgumentParser) -> argparse.Namespace | None:
    """Prompt for one of the supported no-flag execution paths."""
    print("\nAgile Velocity Forecaster")
    print("1. Run end-to-end forecast on default team sprint history")
    print("2. Upload and analyze a custom Jira/Linear CSV export")
    print("3. Adjust backlog size and run instant Monte Carlo simulation")
    try:
        choice = input("Select an option [1-3]: ").strip()
    except EOFError:
        print("No interactive input received. Re-run with --help for non-interactive options.", file=sys.stderr)
        return None

    args = parser.parse_args([])
    if choice == "1":
        return args
    if choice == "2":
        try:
            csv_value = input("Path to Jira/Linear CSV export: ").strip()
        except EOFError:
            print("No CSV path received.", file=sys.stderr)
            return None
        if not csv_value:
            print("A custom CSV path is required for option 2.", file=sys.stderr)
            return None
        args.csv = Path(csv_value)
        return args
    if choice == "3":
        try:
            backlog_value = input("Remaining backlog story points: ").strip()
            args.backlog = float(backlog_value)
        except (EOFError, ValueError):
            print("Backlog must be a positive numeric value.", file=sys.stderr)
            return None
        return args
    print("Please select 1, 2, or 3.", file=sys.stderr)
    return None


def _ensure_history(csv_path: Path) -> None:
    """Generate only the default historical fixture when it is absent."""
    if csv_path.exists():
        return
    if csv_path.resolve() == Path(OUTPUT_PATH).resolve():
        print(f"Default sprint history not found; generating {csv_path}.")
        generate_sprint_data(csv_path)
        return
    raise FileNotFoundError(f"Historical CSV was not found: {csv_path}")


def _velocity_metrics(engine: SprintVelocityEngine) -> dict[str, Any]:
    """Package current velocity, capacity, and flow metrics for PRD synthesis."""
    summary = engine.calculate_sprint_summary()
    if summary.empty:
        raise ValueError("Historical sprint data produced no sprint summaries.")
    metrics = summary.iloc[-1].to_dict()
    metrics["focus_factor"] = engine.calculate_focus_factor()
    metrics.update({f"cycle_time_{key}": value for key, value in engine.calculate_cycle_time_distribution().items()})
    return metrics


def run_pipeline(args: argparse.Namespace) -> dict[str, Any]:
    """Run all planning engines, persist their payload, and return it to callers."""
    _ensure_history(args.csv)
    velocity_engine = SprintVelocityEngine(args.csv)
    velocity_metrics = _velocity_metrics(velocity_engine)
    rolling_velocity = float(velocity_metrics["rolling_3_sprint_velocity"])
    if rolling_velocity <= 0:
        raise ValueError("Rolling velocity is zero; a release forecast cannot be calculated.")

    simulator = MonteCarloReleaseSimulator(
        velocity_engine,
        remaining_backlog=args.backlog,
        trials=args.trials,
    )
    rice_engine = RICEPrioritizationEngine(
        pd.DataFrame(DEFAULT_FEATURES),
        available_sprint_capacity=rolling_velocity,
    )
    synthesizer = ExecutivePRDSynthesizer()
    prd = synthesizer.generate_executive_prd(
        product_name="Agile Velocity Forecaster",
        target_release_date=args.target_date,
        velocity_summary=velocity_metrics,
        monte_carlo_summary=simulator.get_simulation_summary(),
        prioritized_backlog=rice_engine.rank_backlog(),
        anomaly_flags=velocity_engine.detect_delivery_anomalies(),
    )
    payload = synthesizer.export_summary_payload()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if args.save_prd is not None:
        args.save_prd.parent.mkdir(parents=True, exist_ok=True)
        args.save_prd.write_text(prd, encoding="utf-8")

    _print_summary(velocity_metrics, payload["monte_carlo_forecast"], prd, args.output, args.save_prd)
    return payload


def _print_summary(
    velocity_metrics: dict[str, Any],
    forecast: dict[str, Any],
    prd: str,
    payload_path: Path,
    prd_path: Path | None,
) -> None:
    """Print a compact quantitative forecast followed by the full executive PRD."""
    percentiles = forecast["percentile_sprints"]
    dates = forecast.get("projected_completion_dates", {})
    print("\nFORECAST INTELLIGENCE SUMMARY")
    print(f"Rolling 3-sprint velocity: {float(velocity_metrics['rolling_3_sprint_velocity']):.2f} points")
    print(f"Focus factor: {float(velocity_metrics['focus_factor']):.3f} completed points / engineering day")
    print(f"P50 / P80 / P90: {percentiles['p50']} / {percentiles['p80']} / {percentiles['p90']} sprints")
    print(f"P80 projected completion: {dates.get('p80', 'Not available')}")
    print(f"JSON intelligence payload saved to: {payload_path}")
    if prd_path is not None:
        print(f"PRD Markdown saved to: {prd_path}")
    if not os.getenv("OPENAI_API_KEY"):
        print("Notice: OPENAI_API_KEY not set; generated the deterministic no-cost PRD.")
    print("\n" + prd)


def main(argv: Sequence[str] | None = None) -> int:
    """Execute CLI arguments or, with no arguments, present interactive mode."""
    parser = build_parser()
    command_arguments = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(command_arguments) if command_arguments else _interactive_arguments(parser)
    if args is None:
        return 2
    try:
        run_pipeline(args)
    except (FileNotFoundError, OSError, TypeError, ValueError, RuntimeError) as exc:
        print(f"Forecast could not be completed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
