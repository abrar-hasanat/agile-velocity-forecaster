"""Executable end-to-end PRD synthesis report using the four planning engines."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from data.generate_jira_sprints import OUTPUT_PATH, generate_sprint_data
from engine.monte_carlo_simulator import MonteCarloReleaseSimulator
from engine.prd_generator import ExecutivePRDSynthesizer
from engine.rice_prioritizer import RICEPrioritizationEngine
from engine.velocity_engine import SprintVelocityEngine
from test_rice import SAMPLE_BACKLOG


def main() -> None:
    """Synthesize and print a deterministic PRD from synthetic delivery evidence."""
    csv_path = Path(OUTPUT_PATH)
    if not csv_path.exists():
        generate_sprint_data(csv_path)

    velocity_engine = SprintVelocityEngine(csv_path)
    sprint_summary = velocity_engine.calculate_sprint_summary()
    velocity_metrics = sprint_summary.iloc[-1].to_dict()
    velocity_metrics["focus_factor"] = velocity_engine.calculate_focus_factor()
    velocity_metrics.update({f"cycle_time_{key}": value for key, value in velocity_engine.calculate_cycle_time_distribution().items()})

    forecast = MonteCarloReleaseSimulator(
        velocity_engine, remaining_backlog=180, scope_creep_buffer=0.15, trials=10_000
    )
    rice_engine = RICEPrioritizationEngine(pd.DataFrame(SAMPLE_BACKLOG), available_sprint_capacity=45)
    synthesizer = ExecutivePRDSynthesizer()
    prd = synthesizer.generate_executive_prd(
        product_name="Agile Velocity Forecaster",
        target_release_date="2026-12-18",
        velocity_summary=velocity_metrics,
        monte_carlo_summary=forecast.get_simulation_summary(),
        prioritized_backlog=rice_engine.rank_backlog(),
        anomaly_flags=velocity_engine.detect_delivery_anomalies(),
    )
    print(prd)


if __name__ == "__main__":
    main()
