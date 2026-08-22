"""Executable report for the probabilistic sprint-release forecast."""

from __future__ import annotations

from pathlib import Path

from tabulate import tabulate

from data.generate_jira_sprints import OUTPUT_PATH, generate_sprint_data
from engine.monte_carlo_simulator import MonteCarloReleaseSimulator
from engine.velocity_engine import SprintVelocityEngine


def main() -> None:
    """Generate source data if needed, then print a 10,000-trial release forecast."""
    csv_path = Path(OUTPUT_PATH)
    if not csv_path.exists():
        generate_sprint_data(csv_path)

    engine = SprintVelocityEngine(csv_path)
    simulator = MonteCarloReleaseSimulator(
        engine,
        remaining_backlog=180,
        scope_creep_buffer=0.15,
        trials=10_000,
    )
    summary = simulator.get_simulation_summary()
    milestones = summary["percentile_sprints"]
    dates = summary["projected_completion_dates"]

    print("\nMONTE CARLO RELEASE FORECAST (10,000 TRIALS)")
    print(f"Target scope: {summary['target_scope_points']:.0f} points")
    print(tabulate(
        [["P50 (Aggressive)", milestones["p50"], dates["p50"]],
         ["P80 (Standard)", milestones["p80"], dates["p80"]],
         ["P90 (High Confidence)", milestones["p90"], dates["p90"]],
         ["P95 (Defensive)", milestones["p95"], dates["p95"]]],
        headers=["Confidence Target", "Sprints Required", "Projected Completion"],
        tablefmt="github",
    ))
    print("\nCUMULATIVE COMPLETION PROBABILITY")
    print(tabulate(simulator.get_distribution_table(), headers="keys", tablefmt="github", showindex=False))


if __name__ == "__main__":
    main()
