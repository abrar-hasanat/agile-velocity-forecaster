"""Generate deterministic, realistic historical sprint data for local analysis.

The output resembles a Jira or Linear issue export, while retaining one small
planning field (``story_points_added_mid_sprint``) needed to measure scope
creep.  It is deliberately deterministic so examples and automated checks are
repeatable.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd


OUTPUT_PATH: Final[Path] = Path(__file__).with_name("historical_sprints.csv")
RANDOM_SEED: Final[int] = 20260821
TEAM: Final[tuple[str, ...]] = (
    "Ava Chen", "Ben Ortiz", "Chloe Martin", "Diego Patel", "Elena Rossi",
    "Finn Walker", "Grace Kim (QA)", "Harper Lee (Design)", "Ian Moore (PM)",
)
EPICS: Final[tuple[str, ...]] = (
    "Customer Onboarding", "Billing Modernization", "Platform Reliability",
    "Analytics Workspace", "Developer Experience", "Mobile Foundations",
)
ISSUE_TYPES: Final[tuple[str, ...]] = ("Story", "Bug", "Tech Debt", "Spike")


def _phase(sprint_number: int) -> str:
    if sprint_number <= 4:
        return "forming"
    if sprint_number <= 7:
        return "scope_creep"
    return "stabilized"


def generate_sprint_data(output_path: Path | str = OUTPUT_PATH, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Create 12 two-week sprints and persist them as a CSV file.

    Args:
        output_path: Destination for the CSV export.
        seed: Seed used for reproducible synthetic data.

    Returns:
        The generated issue-level data frame.

    Raises:
        OSError: If the destination cannot be created or written.
    """
    rng = np.random.default_rng(seed)
    records: list[dict[str, object]] = []
    ticket_number = 1000
    # These completed-point targets establish the three requested delivery eras.
    completed_targets = [36, 38, 37, 40, 34, 36, 35, 45, 47, 46, 49, 48]
    reliability_targets = [0.90, 0.91, 0.88, 0.92, 0.65, 0.66, 0.65, 0.91, 0.93, 0.92, 0.94, 0.93]

    for sprint_number, (completed_target, reliability) in enumerate(
        zip(completed_targets, reliability_targets, strict=True), start=1
    ):
        phase = _phase(sprint_number)
        issue_count = 26 + (sprint_number % 3)  # 323 issues in total.
        committed_target = int(round(completed_target / reliability))
        points = rng.choice(np.array([1, 2, 3, 5, 8]), size=issue_count, p=[.20, .25, .30, .20, .05])
        # Scale the initial backlog to an intentionally realistic commitment.
        points = np.maximum(1, np.rint(points * committed_target / points.sum()).astype(int))
        points[-1] += committed_target - int(points.sum())
        if points[-1] < 1:
            points[-1] = 1
            points[0] -= 1

        bug_probability = .15 if phase == "forming" else (.24 if phase == "scope_creep" else .12)
        types = rng.choice(ISSUE_TYPES, size=issue_count, p=[1 - bug_probability - .12 - .05, bug_probability, .12, .05])
        # Select done tickets until the target is reached; point completion can be
        # partial in the export, reflecting work carried into the next sprint.
        order = rng.permutation(issue_count)
        remaining = completed_target
        completed = np.zeros(issue_count, dtype=int)
        for index in order:
            if remaining <= 0:
                break
            completed[index] = min(int(points[index]), remaining)
            remaining -= completed[index]

        added = np.zeros(issue_count, dtype=int)
        if phase == "scope_creep":
            # Added work is a 29-35% increment to initial scope, above alert level.
            added_indices = rng.choice(issue_count, size=4, replace=False)
            # A fixed 18-point increment ensures the 25% alert threshold is
            # materially breached even in the largest scope-creep sprint.
            added[added_indices] = np.array([3, 5, 5, 5])
            points[added_indices] += added[added_indices]

        for index in range(issue_count):
            issue_type = str(types[index])
            done = completed[index] == points[index] and completed[index] > 0
            status = "Done" if done else ("Blocked" if rng.random() < .18 else "In Progress")
            base_cycle = {"Story": 4.5, "Bug": 2.8, "Tech Debt": 5.8, "Spike": 3.5}[issue_type]
            cycle_time = float(np.clip(rng.normal(base_cycle, 1.15), .5, 13.5))
            records.append({
                "ticket_id": f"AVF-{ticket_number}",
                "sprint_id": f"SPR-{sprint_number:02d}",
                "sprint_name": f"Sprint {sprint_number}",
                "story_points_committed": int(points[index]),
                "story_points_completed": int(completed[index]),
                "issue_type": issue_type,
                "cycle_time_days": round(cycle_time, 2),
                "assignee": str(rng.choice(TEAM)),
                "status": status,
                "priority": str(rng.choice(["P0", "P1", "P2", "P3"], p=[.04, .22, .48, .26])),
                "epic_name": str(rng.choice(EPICS)),
                "story_points_added_mid_sprint": int(added[index]),
            })
            ticket_number += 1

    frame = pd.DataFrame.from_records(records)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(destination, index=False)
    return frame


def main() -> None:
    """Generate the default historical data set from the command line."""
    parser = argparse.ArgumentParser(description="Generate synthetic Jira sprint history.")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH, help="CSV destination")
    args = parser.parse_args()
    frame = generate_sprint_data(args.output)
    print(f"Generated {len(frame)} tickets across {frame['sprint_id'].nunique()} sprints: {args.output}")


if __name__ == "__main__":
    main()
