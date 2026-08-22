"""Sprint velocity, capacity, flow, and delivery-risk calculations."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd


REQUIRED_COLUMNS: Final[set[str]] = {
    "ticket_id", "sprint_id", "sprint_name", "story_points_committed",
    "story_points_completed", "issue_type", "cycle_time_days", "assignee",
    "status", "priority", "epic_name",
}


class SprintVelocityEngine:
    """Analyse issue-level sprint exports using explicit, reproducible metrics.

    Args:
        data: A Jira/Linear-style issue data frame, or a path to its CSV export.
        engineering_team_size: Number of engineers available for capacity work.
        sprint_length_days: Working days in each sprint.
    """

    def __init__(self, data: pd.DataFrame | str | Path, engineering_team_size: int = 6, sprint_length_days: int = 10) -> None:
        if engineering_team_size <= 0 or sprint_length_days <= 0:
            raise ValueError("engineering_team_size and sprint_length_days must be positive.")
        frame = pd.read_csv(data) if isinstance(data, (str, Path)) else data.copy()
        self._validate(frame)
        self.data = frame
        self.engineering_team_size = engineering_team_size
        self.sprint_length_days = sprint_length_days

    @staticmethod
    def _validate(frame: pd.DataFrame) -> None:
        """Validate schema and numeric values before calculations."""
        missing = REQUIRED_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing))}")
        if frame.empty:
            raise ValueError("Dataset must contain at least one ticket.")
        for column in ("story_points_committed", "story_points_completed", "cycle_time_days"):
            values = pd.to_numeric(frame[column], errors="coerce")
            if values.isna().any() or (values < 0).any():
                raise ValueError(f"Column '{column}' must contain non-negative numeric values.")
            frame[column] = values
        if (frame["story_points_completed"] > frame["story_points_committed"]).any():
            raise ValueError("Completed story points cannot exceed committed story points per ticket.")

    def _sprint_groups(self) -> pd.core.groupby.generic.DataFrameGroupBy:
        return self.data.groupby(["sprint_id", "sprint_name"], sort=False, as_index=False)

    def calculate_sprint_summary(self) -> pd.DataFrame:
        """Return commitment, velocity, reliability and quality metrics per sprint."""
        summary = self._sprint_groups().agg(
            committed_points=("story_points_committed", "sum"),
            completed_points=("story_points_completed", "sum"),
        )
        bug_points = (self.data.loc[self.data["issue_type"] == "Bug"]
                      .groupby("sprint_id", sort=False)["story_points_completed"].sum())
        summary["bug_completed_points"] = summary["sprint_id"].map(bug_points).fillna(0)
        summary["velocity"] = summary["completed_points"]
        summary["commitment_reliability_pct"] = np.where(
            summary["committed_points"] > 0,
            summary["completed_points"] / summary["committed_points"] * 100,
            np.nan,
        )
        summary["bug_to_feature_ratio"] = np.where(
            summary["completed_points"] - summary["bug_completed_points"] > 0,
            summary["bug_completed_points"] / (summary["completed_points"] - summary["bug_completed_points"]),
            np.nan,
        )
        summary["rolling_3_sprint_velocity"] = summary["velocity"].rolling(3, min_periods=1).mean()
        summary["historical_average_velocity"] = summary["velocity"].expanding().mean()
        return summary.drop(columns="bug_completed_points").round(2)

    def calculate_cycle_time_distribution(self) -> dict[str, float]:
        """Calculate aggregate cycle-time mean, spread, and key percentiles in days."""
        values = self.data["cycle_time_days"].to_numpy(dtype=float)
        return {
            "mean": round(float(np.mean(values)), 2),
            "standard_deviation": round(float(np.std(values, ddof=0)), 2),
            "p50": round(float(np.percentile(values, 50)), 2),
            "p85": round(float(np.percentile(values, 85)), 2),
            "p95": round(float(np.percentile(values, 95)), 2),
        }

    def calculate_focus_factor(self) -> float:
        """Return completed points per available engineering day across all sprints."""
        sprint_count = self.data["sprint_id"].nunique()
        available_days = sprint_count * self.engineering_team_size * self.sprint_length_days
        return round(float(self.data["story_points_completed"].sum() / available_days), 3)

    def detect_delivery_anomalies(self) -> list[dict[str, str]]:
        """Flag scope creep, sustained under-delivery, and quality regressions."""
        alerts: list[dict[str, str]] = []
        summary = self.calculate_sprint_summary()
        if "story_points_added_mid_sprint" in self.data.columns:
            additions = self.data.groupby("sprint_id", sort=False)["story_points_added_mid_sprint"].sum()
            for row in summary.itertuples(index=False):
                added = float(additions.get(row.sprint_id, 0))
                initial = row.committed_points - added
                if initial > 0 and added / initial > .25:
                    alerts.append({"type": "High Scope Creep", "sprint": str(row.sprint_name), "severity": "Critical", "message": f"{added / initial:.0%} of initial scope was added mid-sprint."})
        under_delivery = summary["commitment_reliability_pct"] < 75
        start: int | None = None
        for index, is_low in enumerate(under_delivery):
            if is_low and start is None:
                start = index
            if start is not None and (not is_low or index == len(under_delivery) - 1):
                end = index if is_low else index - 1
                if end - start + 1 >= 2:
                    alerts.append({"type": "Chronic Under-Delivery", "sprint": f"{summary.iloc[start]['sprint_name']} to {summary.iloc[end]['sprint_name']}", "severity": "Critical", "message": "Commitment reliability was below 75% for two or more consecutive sprints."})
                start = None
        for row in summary.itertuples(index=False):
            bug_share = (self.data.loc[(self.data["sprint_id"] == row.sprint_id) & (self.data["issue_type"] == "Bug"), "story_points_completed"].sum() / row.completed_points) if row.completed_points else 0
            if bug_share > .30:
                alerts.append({"type": "Quality Regression", "sprint": str(row.sprint_name), "severity": "Critical", "message": f"Bug work represented {bug_share:.0%} of completed story points."})
        return alerts
