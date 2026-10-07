"""Probabilistic release forecasting based on observed sprint velocity."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd

from engine.velocity_engine import SprintVelocityEngine


class MonteCarloReleaseSimulator:
    """Forecast backlog completion by resampling historical sprint velocities.

    Each trial samples completed story points with replacement from the team's
    observed sprint history until the scoped backlog is delivered. Percentile
    milestones use the ``higher`` quantile method, so a P90 commitment always
    represents a whole-sprint target with at least 90% simulated confidence.

    Args:
        velocity_engine: Validated source of historical completed points.
        remaining_backlog: Unfinished product backlog in story points.
        scope_creep_buffer: Non-negative proportional scope allowance. ``0.15``
            expands a 200-point backlog to 230 points.
        trials: Number of independent simulations to run.
        start_date: First day of the forecast. Defaults to today's local date.
        sprint_length_days: Calendar duration of one sprint.
        random_seed: Optional seed for repeatable forecasts.
    """

    _PERCENTILES: tuple[int, ...] = (50, 80, 90)

    def __init__(
        self,
        velocity_engine: SprintVelocityEngine,
        remaining_backlog: float,
        scope_creep_buffer: float = 0.15,
        trials: int = 10_000,
        start_date: date | datetime | str | None = None,
        sprint_length_days: int = 14,
        random_seed: int | None = 42,
    ) -> None:
        if not isinstance(velocity_engine, SprintVelocityEngine):
            raise TypeError("velocity_engine must be an instance of SprintVelocityEngine.")
        if not self._is_positive_finite_number(remaining_backlog):
            raise ValueError("remaining_backlog must be a positive finite number.")
        if not self._is_non_negative_finite_number(scope_creep_buffer):
            raise ValueError("scope_creep_buffer must be a non-negative finite number.")
        if not isinstance(trials, int) or trials <= 0:
            raise ValueError("trials must be a positive integer.")
        if not isinstance(sprint_length_days, int) or sprint_length_days <= 0:
            raise ValueError("sprint_length_days must be a positive integer.")

        velocities = velocity_engine.calculate_sprint_summary()["completed_points"].to_numpy(dtype=float)
        self.historical_velocities = velocities[np.isfinite(velocities) & (velocities >= 0)]
        if self.historical_velocities.size == 0 or not (self.historical_velocities > 0).any():
            raise ValueError("Historical data must include at least one sprint with completed points.")

        self.remaining_backlog = float(remaining_backlog)
        self.scope_creep_buffer = float(scope_creep_buffer)
        self.total_target_scope = self.remaining_backlog * (1 + self.scope_creep_buffer)
        self.trials = trials
        self.start_date = self._coerce_date(start_date)
        self.sprint_length_days = sprint_length_days
        self.random_seed = random_seed
        self._simulated_sprints: np.ndarray | None = None

    @staticmethod
    def _is_positive_finite_number(value: object) -> bool:
        """Return whether a value is numeric, finite, and strictly positive."""
        return (
            isinstance(value, (int, float, np.number))
            and not isinstance(value, bool)
            and bool(np.isfinite(value))
            and value > 0
        )

    @staticmethod
    def _is_non_negative_finite_number(value: object) -> bool:
        """Return whether a value is numeric, finite, and non-negative."""
        return (
            isinstance(value, (int, float, np.number))
            and not isinstance(value, bool)
            and bool(np.isfinite(value))
            and value >= 0
        )

    @staticmethod
    def _coerce_date(value: date | datetime | str | None) -> date:
        """Convert accepted date inputs to a calendar date."""
        if value is None:
            return date.today()
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("start_date must be an ISO-8601 date (YYYY-MM-DD).") from exc
        raise TypeError("start_date must be a date, datetime, ISO-8601 string, or None.")

    def run_simulation(self) -> np.ndarray:
        """Run all trials and return the required sprint count for each trial.

        Sampling is performed in batches for the active trials only. This keeps
        the method efficient while preserving the equivalent per-trial process
        of repeatedly calling ``numpy.random.choice(..., replace=True)``.
        """
        generator = np.random.default_rng(self.random_seed)
        cumulative = np.zeros(self.trials, dtype=float)
        sprints = np.zeros(self.trials, dtype=int)
        active = np.ones(self.trials, dtype=bool)

        while active.any():
            active_count = int(active.sum())
            sampled_velocity = generator.choice(self.historical_velocities, size=active_count, replace=True)
            cumulative[active] += sampled_velocity
            sprints[active] += 1
            active &= cumulative < self.total_target_scope

        self._simulated_sprints = sprints
        return sprints.copy()

    def _results(self) -> np.ndarray:
        """Return simulation results, generating them lazily when necessary."""
        if self._simulated_sprints is None:
            self.run_simulation()
        assert self._simulated_sprints is not None
        return self._simulated_sprints

    def probability_of_meeting_deadline(self, target_sprints: int) -> float:
        """Return the probability of finishing on or before ``target_sprints``."""
        if not isinstance(target_sprints, int) or target_sprints <= 0:
            raise ValueError("target_sprints must be a positive integer.")
        return float(np.mean(self._results() <= target_sprints))

    def _percentile_sprints(self) -> dict[str, int]:
        """Calculate conservative whole-sprint confidence milestones."""
        results = self._results()
        return {
            f"p{percentile}": int(np.percentile(results, percentile, method="higher"))
            for percentile in self._PERCENTILES
        }

    def get_distribution_table(self) -> pd.DataFrame:
        """Return cumulative completion probability at every simulated sprint count."""
        results = self._results()
        counts = np.arange(int(results.min()), int(results.max()) + 1)
        cumulative_trials = np.array([(results <= count).sum() for count in counts])
        probabilities = cumulative_trials / self.trials
        return pd.DataFrame({
            "sprint_count": counts,
            "trials_completed": cumulative_trials,
            "cumulative_probability": probabilities,
            "cumulative_probability_pct": np.round(probabilities * 100, 2),
        })

    def get_simulation_summary(self) -> dict[str, Any]:
        """Return delivery milestones, calendar projections, and confidence metrics."""
        results = self._results()
        percentiles = self._percentile_sprints()
        completion_dates = {
            label: (self.start_date + timedelta(days=sprints * self.sprint_length_days)).isoformat()
            for label, sprints in percentiles.items()
        }
        confidence = {
            label: round(self.probability_of_meeting_deadline(sprints), 4)
            for label, sprints in percentiles.items()
        }
        return {
            "remaining_backlog_points": self.remaining_backlog,
            "scope_creep_buffer_pct": round(self.scope_creep_buffer * 100, 2),
            "target_scope_points": round(self.total_target_scope, 2),
            "trials": self.trials,
            "historical_velocity_mean": round(float(np.mean(self.historical_velocities)), 2),
            "historical_velocity_standard_deviation": round(float(np.std(self.historical_velocities)), 2),
            "mean_sprints": round(float(np.mean(results)), 2),
            "standard_deviation_sprints": round(float(np.std(results)), 2),
            "percentile_sprints": percentiles,
            "projected_completion_dates": completion_dates,
            "confidence_distribution": confidence,
        }
