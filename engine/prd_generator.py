"""Executive PRD synthesis from Agile delivery and prioritization metrics."""

from __future__ import annotations

from datetime import date
import json
import os
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd


class ExecutivePRDSynthesizer:
    """Produce a board-ready release PRD from quantitative planning evidence.

    The default renderer is deterministic, offline, and has no model cost. An
    explicitly supplied API key, or ``OPENAI_API_KEY`` in the environment,
    enables an optional ``gpt-4o-mini`` editorial pass through Chat Completions.
    """

    def __init__(self) -> None:
        self._payload: dict[str, Any] | None = None

    def generate_executive_prd(
        self,
        product_name: str,
        target_release_date: str,
        velocity_summary: dict[str, Any],
        monte_carlo_summary: dict[str, Any],
        prioritized_backlog: pd.DataFrame,
        anomaly_flags: list[dict[str, Any]],
        api_key: Optional[str] = None,
    ) -> str:
        """Generate and retain a Markdown PRD from delivery-planning evidence.

        Args:
            product_name: Product or initiative name used in the executive memo.
            target_release_date: Stakeholder milestone as an ISO date.
            velocity_summary: Sprint velocity and capacity metrics.
            monte_carlo_summary: Output from ``MonteCarloReleaseSimulator``.
            prioritized_backlog: Output from ``RICEPrioritizationEngine``.
            anomaly_flags: Delivery risks from ``SprintVelocityEngine``.
            api_key: Optional OpenAI key for an editorial Chat Completions pass.

        Returns:
            A complete Markdown PRD.

        Raises:
            ValueError: If required input metrics or backlog columns are absent.
            RuntimeError: If the optional OpenAI request cannot be completed.
        """
        self._validate_inputs(
            product_name, target_release_date, velocity_summary, monte_carlo_summary,
            prioritized_backlog, anomaly_flags,
        )
        deterministic_prd = self._render_deterministic_prd(
            product_name, target_release_date, velocity_summary, monte_carlo_summary,
            prioritized_backlog, anomaly_flags,
        )
        resolved_key = api_key or os.getenv("OPENAI_API_KEY")
        prd = self._generate_with_openai(deterministic_prd, resolved_key) if resolved_key else deterministic_prd
        self._payload = self._build_payload(
            product_name, target_release_date, velocity_summary, monte_carlo_summary,
            prioritized_backlog, anomaly_flags, prd,
        )
        return prd

    @staticmethod
    def _validate_inputs(
        product_name: str,
        target_release_date: str,
        velocity_summary: dict[str, Any],
        monte_carlo_summary: dict[str, Any],
        prioritized_backlog: pd.DataFrame,
        anomaly_flags: list[dict[str, Any]],
    ) -> None:
        """Validate synthesis inputs early to keep executive output trustworthy."""
        if not isinstance(product_name, str) or not product_name.strip():
            raise ValueError("product_name must be a non-empty string.")
        try:
            date.fromisoformat(target_release_date)
        except (TypeError, ValueError) as exc:
            raise ValueError("target_release_date must be an ISO-8601 date (YYYY-MM-DD).") from exc
        if not isinstance(velocity_summary, dict) or not velocity_summary:
            raise ValueError("velocity_summary must be a non-empty dictionary.")
        if not isinstance(monte_carlo_summary, dict) or not monte_carlo_summary:
            raise ValueError("monte_carlo_summary must be a non-empty dictionary.")
        if not isinstance(prioritized_backlog, pd.DataFrame) or prioritized_backlog.empty:
            raise ValueError("prioritized_backlog must be a non-empty pandas DataFrame.")
        required_backlog = {"feature_id", "title", "rice_score", "strategic_quadrant", "effort_story_points"}
        missing = required_backlog - set(prioritized_backlog.columns)
        if missing:
            raise ValueError(f"prioritized_backlog is missing columns: {', '.join(sorted(missing))}")
        if not isinstance(anomaly_flags, list):
            raise TypeError("anomaly_flags must be a list of risk dictionaries.")
        percentiles = monte_carlo_summary.get("percentile_sprints", {})
        if not isinstance(percentiles, dict) or not {"p50", "p80", "p90"}.issubset(percentiles):
            raise ValueError("monte_carlo_summary must include p50, p80, and p90 percentile_sprints.")

    @staticmethod
    def _metric(metrics: dict[str, Any], *keys: str, default: Any = "Not available") -> Any:
        """Return the first present metric key, supporting caller naming variants."""
        for key in keys:
            if key in metrics and metrics[key] is not None:
                return metrics[key]
        return default

    @staticmethod
    def _format_number(value: Any, digits: int = 2) -> str:
        """Render a numeric value safely for an executive-facing Markdown table."""
        try:
            return f"{float(value):,.{digits}f}"
        except (TypeError, ValueError):
            return str(value)

    @staticmethod
    def _markdown_cell(value: Any) -> str:
        """Escape a Markdown-table cell without obscuring its business meaning."""
        return str(value).replace("|", "\\|").replace("\n", " ")

    def _render_deterministic_prd(
        self,
        product_name: str,
        target_release_date: str,
        velocity_summary: dict[str, Any],
        monte_carlo_summary: dict[str, Any],
        prioritized_backlog: pd.DataFrame,
        anomaly_flags: list[dict[str, Any]],
    ) -> str:
        """Render the no-cost deterministic PRD using supplied measured values."""
        target_scope = self._metric(monte_carlo_summary, "target_scope_points", "remaining_backlog_points")
        rolling_velocity = self._metric(velocity_summary, "rolling_3_sprint_velocity", "velocity")
        focus_factor = self._metric(velocity_summary, "focus_factor")
        percentile_sprints = monte_carlo_summary["percentile_sprints"]
        dates = monte_carlo_summary.get("projected_completion_dates", {})
        confidence = monte_carlo_summary.get("confidence_distribution", {})
        roadmap = self._roadmap_rows(prioritized_backlog)
        risk_rows = self._risk_rows(anomaly_flags)

        forecast_rows = []
        for label, planning_posture in (("p50", "Aggressive / median"), ("p80", "Standard PM commitment"), ("p90", "High-confidence executive SLA")):
            forecast_rows.append(
                f"| {label.upper()} — {planning_posture} | {percentile_sprints[label]} | "
                f"{confidence.get(label, 'Not available')} | {dates.get(label, 'Not available')} |"
            )
        roadmap_markdown = "\n".join(roadmap) or "| No capacity-qualified features | — | — | — |"
        risks_markdown = "\n".join(risk_rows) or "| No active empirical anomalies | Continue weekly control-chart review | Monitor | Maintain current operating cadence |"

        return f"""# Product Requirement Document & Release Strategy: {product_name}

## 1. Executive Summary & Target Milestone

**Decision requested:** align the release plan to the P80 forecast and fund only the capacity-qualified RICE roadmap until the next sprint review. The modeled release scope is **{self._format_number(target_scope, 0)} story points**, with a rolling delivery velocity of **{self._format_number(rolling_velocity)} points per sprint** and a focus factor of **{self._format_number(focus_factor, 3)} completed points per engineering day**. The stakeholder target milestone is **{target_release_date}**.

## 2. Probabilistic Monte Carlo Delivery Forecast

| Confidence milestone | Sprints required | Simulated completion confidence | Calendar completion milestone |
| --- | ---: | ---: | --- |
{chr(10).join(forecast_rows)}

Planning position: use P80 as the operating commitment; reserve P90 for contractual, board, or externally committed dates. Escalate immediately if the target milestone precedes the P80 calendar forecast.

## 3. Prioritized Feature Roadmap (RICE Framework)

The following features are within the ranked sprint-capacity cutoff. **Quick Wins / High ROI** should be protected first; **Strategic Bets** should proceed only with explicit milestone and dependency ownership.

| Rank | Feature | RICE score | Strategic quadrant | Effort (points) |
| ---: | --- | ---: | --- | ---: |
{roadmap_markdown}

## 4. Empirical Agile Risk Register & DMAIC Mitigation Matrix

| Delivery risk | Likely root cause | Severity | DMAIC / Lean-Agile counter-measure |
| --- | --- | --- | --- |
{risks_markdown}

**Governance cadence:** review velocity, delivery confidence, scope changes, quality ratio, and cycle-time outliers at every sprint review. Re-baseline the forecast after material scope change or two consecutive reliability breaches.
"""

    def _roadmap_rows(self, backlog: pd.DataFrame) -> list[str]:
        """Extract capacity-qualified roadmap rows in rank order."""
        roadmap = backlog.copy()
        if "within_sprint_capacity" in roadmap.columns:
            roadmap = roadmap.loc[roadmap["within_sprint_capacity"].fillna(False).astype(bool)]
        elif "capacity_recommendation" in roadmap.columns:
            roadmap = roadmap.loc[roadmap["capacity_recommendation"] == "Recommended this sprint"]
        if "priority_rank" in roadmap.columns:
            roadmap = roadmap.sort_values("priority_rank", kind="stable")
        rows: list[str] = []
        for index, row in roadmap.iterrows():
            rank = row.get("priority_rank", index + 1)
            rows.append(
                "| {rank} | {feature} | {score} | {quadrant} | {effort} |".format(
                    rank=self._markdown_cell(rank),
                    feature=self._markdown_cell(f"{row['feature_id']}: {row['title']}"),
                    score=self._format_number(row["rice_score"]),
                    quadrant=self._markdown_cell(row["strategic_quadrant"]),
                    effort=self._format_number(row["effort_story_points"], 1),
                )
            )
        return rows

    def _risk_rows(self, anomaly_flags: list[dict[str, Any]]) -> list[str]:
        """Map observed anomalies to practical DMAIC counter-measures."""
        playbooks = {
            "High Scope Creep": ("Uncontrolled mid-sprint demand and weak change triage", "Critical", "Define a change policy; measure added points daily; route additions to the next sprint unless the Product Owner trades equivalent scope."),
            "Chronic Under-Delivery": ("Over-commitment, unplanned work, or persistent flow blockers", "Critical", "Measure reliability and blocked time; analyze top causes; improve WIP limits and plan from the trailing velocity distribution."),
            "Quality Regression": ("Escaping defects or deferred quality work", "Critical", "Measure bug-point share; analyze defect origin; strengthen acceptance criteria, automated regression coverage, and Definition of Done."),
            "Cycle Time Outlier": ("Dependency queues, oversized work, or bottlenecked review/testing", "High", "Measure aging WIP and P95 cycle time; analyze queue stages; split work and enforce pull-based WIP limits."),
        }
        rows: list[str] = []
        for flag in anomaly_flags:
            risk_type = str(flag.get("type", "Delivery Risk"))
            cause, default_severity, mitigation = playbooks.get(
                risk_type,
                ("Delivery signal requires root-cause analysis", "Medium", "Define the failure mode, measure its leading indicator, and assign an owner for the next sprint experiment."),
            )
            severity = str(flag.get("severity", default_severity))
            context = str(flag.get("message", ""))
            risk = f"{risk_type}: {context}" if context else risk_type
            rows.append(
                f"| {self._markdown_cell(risk)} | {self._markdown_cell(cause)} | "
                f"{self._markdown_cell(severity)} | {self._markdown_cell(mitigation)} |"
            )
        return rows

    @staticmethod
    def _generate_with_openai(deterministic_prd: str, api_key: str) -> str:
        """Request a concise executive editorial pass using Chat Completions."""
        request_body = {
            "model": "gpt-4o-mini",
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a Principal Technical Product Manager. Preserve every quantitative value and all four required Markdown sections. Improve only executive clarity, decision framing, and concise Agile risk language. Return Markdown only.",
                },
                {"role": "user", "content": deterministic_prd},
            ],
        }
        request = Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(request_body).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
        except (HTTPError, URLError, KeyError, IndexError, json.JSONDecodeError) as exc:
            raise RuntimeError("OpenAI PRD editorial request failed; retry or omit the API key for deterministic output.") from exc
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("OpenAI PRD editorial request returned empty content.")
        return content.strip()

    def _build_payload(
        self,
        product_name: str,
        target_release_date: str,
        velocity_summary: dict[str, Any],
        monte_carlo_summary: dict[str, Any],
        prioritized_backlog: pd.DataFrame,
        anomaly_flags: list[dict[str, Any]],
        prd: str,
    ) -> dict[str, Any]:
        """Build a JSON-safe export payload after a successful synthesis run."""
        return self._json_safe({
            "product_name": product_name,
            "target_release_date": target_release_date,
            "velocity_metrics": velocity_summary,
            "monte_carlo_forecast": monte_carlo_summary,
            "prioritized_backlog": prioritized_backlog.to_dict(orient="records"),
            "delivery_anomalies": anomaly_flags,
            "prd_markdown": prd,
        })

    @staticmethod
    def _json_safe(value: Any) -> Any:
        """Convert pandas and NumPy values into standard JSON-compatible values."""
        if value is pd.NA:
            return None
        if isinstance(value, (float, np.floating)) and np.isnan(value):
            return None
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, np.generic):
            return ExecutivePRDSynthesizer._json_safe(value.item())
        if isinstance(value, dict):
            return {str(key): ExecutivePRDSynthesizer._json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [ExecutivePRDSynthesizer._json_safe(item) for item in value]
        if isinstance(value, (pd.Timestamp, date)):
            return value.isoformat()
        return str(value)

    def export_summary_payload(self) -> dict[str, Any]:
        """Return a detached JSON-serializable payload from the latest PRD run."""
        if self._payload is None:
            raise RuntimeError("Generate an executive PRD before exporting its summary payload.")
        return json.loads(json.dumps(self._payload))
