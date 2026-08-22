"""Executable validation report for the Agile Velocity Forecaster foundation."""

from __future__ import annotations

from pathlib import Path

from tabulate import tabulate

from data.generate_jira_sprints import OUTPUT_PATH, generate_sprint_data
from engine.velocity_engine import SprintVelocityEngine


def main() -> None:
    """Generate missing data and print the historical delivery health report."""
    csv_path = Path(OUTPUT_PATH)
    if not csv_path.exists():
        generate_sprint_data(csv_path)
    engine = SprintVelocityEngine(csv_path)
    summary = engine.calculate_sprint_summary()
    print("\n12-SPRINT HISTORICAL VELOCITY")
    print(tabulate(summary, headers="keys", tablefmt="github", showindex=False, floatfmt=".2f"))
    print(f"\nRolling 3-sprint velocity: {summary.iloc[-1]['rolling_3_sprint_velocity']:.2f} points")
    print(f"Focus factor: {engine.calculate_focus_factor():.3f} completed points / engineering day")
    cycle = engine.calculate_cycle_time_distribution()
    print("\nCYCLE TIME PERCENTILES")
    print(tabulate([[cycle['p50'], cycle['p85'], cycle['p95']]], headers=["P50", "P85", "P95"], tablefmt="github", floatfmt=".2f"))
    print("\nACTIVE DELIVERY ANOMALIES")
    anomalies = engine.detect_delivery_anomalies()
    print(tabulate(anomalies, headers="keys", tablefmt="github") if anomalies else "No active delivery anomalies.")


if __name__ == "__main__":
    main()
