"""RICE scoring and capacity-aware backlog prioritization."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

import numpy as np
import pandas as pd


REQUIRED_FEATURE_COLUMNS: Final[set[str]] = {
    "feature_id",
    "title",
    "reach",
    "impact",
    "confidence",
    "effort_story_points",
    "strategic_theme",
}
VALID_IMPACT_SCORES: Final[set[float]] = {0.25, 0.5, 1.0, 2.0, 3.0}


class RICEPrioritizationEngine:
    """Rank product features by expected value, confidence, and delivery effort.

    Features are classified relative to the supplied portfolio: an opportunity
    score of ``reach * impact`` at or above the portfolio median is high
    impact/reach, and effort at or below the portfolio median is low effort.
    This makes the quadrant labels meaningful for the actual release candidate
    set rather than relying on an arbitrary reach threshold.

    Args:
        features: Feature records as a data frame or a sequence of mappings.
        available_sprint_capacity: Optional available points for the upcoming
            sprint. When supplied, ranked features are marked through the first
            capacity cutoff.
    """

    def __init__(
        self,
        features: pd.DataFrame | Sequence[Mapping[str, object]],
        available_sprint_capacity: float | None = None,
    ) -> None:
        if isinstance(features, pd.DataFrame):
            frame = features.copy()
        elif isinstance(features, Sequence) and not isinstance(features, (str, bytes)):
            frame = pd.DataFrame.from_records(features)
        else:
            raise TypeError("features must be a pandas DataFrame or a sequence of feature mappings.")

        self._validate_features(frame)
        if available_sprint_capacity is not None and not self._is_positive_number(available_sprint_capacity):
            raise ValueError("available_sprint_capacity must be a positive finite number when provided.")

        self.features = frame
        self.available_sprint_capacity = (
            float(available_sprint_capacity) if available_sprint_capacity is not None else None
        )

    @staticmethod
    def _is_positive_number(value: object) -> bool:
        """Return whether a value is finite, numeric, and strictly positive."""
        return (
            isinstance(value, (int, float, np.number))
            and not isinstance(value, bool)
            and bool(np.isfinite(value))
            and value > 0
        )

    @classmethod
    def _validate_features(cls, frame: pd.DataFrame) -> None:
        """Validate feature schema and RICE inputs before ranking."""
        missing = REQUIRED_FEATURE_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"Features are missing required columns: {', '.join(sorted(missing))}")
        if frame.empty:
            raise ValueError("At least one candidate feature is required.")
        if frame["feature_id"].isna().any() or frame["feature_id"].astype(str).str.strip().eq("").any():
            raise ValueError("feature_id values must be non-empty.")
        if frame["feature_id"].duplicated().any():
            raise ValueError("feature_id values must be unique.")
        for text_column in ("title", "strategic_theme"):
            if frame[text_column].isna().any() or frame[text_column].astype(str).str.strip().eq("").any():
                raise ValueError(f"{text_column} values must be non-empty.")
        for numeric_column in ("reach", "impact", "confidence", "effort_story_points"):
            values = pd.to_numeric(frame[numeric_column], errors="coerce")
            if values.isna().any() or (~np.isfinite(values)).any() or (values <= 0).any():
                raise ValueError(f"{numeric_column} values must be positive finite numbers.")
            frame[numeric_column] = values.astype(float)
        if not frame["impact"].isin(VALID_IMPACT_SCORES).all():
            allowed = ", ".join(str(value) for value in sorted(VALID_IMPACT_SCORES))
            raise ValueError(f"impact must use a standard RICE score: {allowed}.")
        if (frame["confidence"] > 1).any():
            raise ValueError("confidence must be expressed as a proportion greater than 0 and at most 1.")

    @staticmethod
    def _quadrant(high_opportunity: bool, low_effort: bool) -> tuple[str, str]:
        """Map opportunity and effort signals to a strategic quadrant and badge."""
        if high_opportunity and low_effort:
            return "Quick Win / High ROI", "QUICK_WIN"
        if high_opportunity:
            return "Strategic Bet", "STRATEGIC_BET"
        if low_effort:
            return "Low-Hanging Fruit", "LOW_HANGING_FRUIT"
        return "Resource Trap / Deprioritize", "RESOURCE_TRAP"

    def rank_backlog(self) -> pd.DataFrame:
        """Return a RICE-ranked backlog with quadrant and capacity recommendations."""
        ranked = self.features.copy()
        ranked["expected_value"] = ranked["reach"] * ranked["impact"] * ranked["confidence"]
        ranked["rice_score"] = ranked["expected_value"] / ranked["effort_story_points"]
        maximum_score = float(ranked["rice_score"].max())
        ranked["normalized_rice_score"] = ranked["rice_score"] / maximum_score * 100
        ranked["value_to_effort_ratio"] = ranked["rice_score"]
        opportunity = ranked["reach"] * ranked["impact"]
        high_opportunity = opportunity >= opportunity.median()
        low_effort = ranked["effort_story_points"] <= ranked["effort_story_points"].median()
        quadrants = [self._quadrant(bool(high), bool(low)) for high, low in zip(high_opportunity, low_effort)]
        ranked[["strategic_quadrant", "quadrant_badge"]] = pd.DataFrame(quadrants, index=ranked.index)
        ranked = ranked.sort_values(["rice_score", "feature_id"], ascending=[False, True], kind="stable").reset_index(drop=True)
        ranked["priority_rank"] = np.arange(1, len(ranked) + 1)
        ranked["cumulative_story_points"] = ranked["effort_story_points"].cumsum()

        if self.available_sprint_capacity is None:
            ranked["within_sprint_capacity"] = pd.NA
            ranked["capacity_recommendation"] = "Capacity not supplied"
        else:
            ranked["within_sprint_capacity"] = ranked["cumulative_story_points"] <= self.available_sprint_capacity
            ranked["capacity_recommendation"] = np.where(
                ranked["within_sprint_capacity"],
                "Recommended this sprint",
                "Below capacity cutoff",
            )
        return ranked.round({
            "expected_value": 2,
            "rice_score": 2,
            "normalized_rice_score": 2,
            "value_to_effort_ratio": 2,
            "cumulative_story_points": 2,
        })

    def get_theme_allocation(self) -> dict[str, float]:
        """Return each theme's percentage share of total confidence-adjusted value.

        The percentage is based on RICE's numerator (reach × impact ×
        confidence), avoiding a theme allocation distortion caused by a single
        small-effort feature. Story points and per-feature RICE values remain
        available in :meth:`rank_backlog` for release-planning drill-down.
        """
        ranked = self.rank_backlog()
        theme_value = ranked.groupby("strategic_theme", sort=True)["expected_value"].sum()
        total_value = float(theme_value.sum())
        return {theme: round(float(value / total_value * 100), 2) for theme, value in theme_value.items()}
