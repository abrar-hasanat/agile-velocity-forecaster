"""Executable RICE prioritization report for a 45-point enterprise sprint."""

from __future__ import annotations

import pandas as pd
from tabulate import tabulate

from engine.rice_prioritizer import RICEPrioritizationEngine


SAMPLE_BACKLOG: list[dict[str, object]] = [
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


def main() -> None:
    """Rank the sample backlog and print strategic/capacity recommendations."""
    engine = RICEPrioritizationEngine(pd.DataFrame(SAMPLE_BACKLOG), available_sprint_capacity=45)
    ranked = engine.rank_backlog()
    display_columns = [
        "priority_rank", "feature_id", "title", "rice_score", "normalized_rice_score",
        "strategic_quadrant", "effort_story_points", "cumulative_story_points",
        "capacity_recommendation",
    ]
    print("\nRANKED RICE BACKLOG")
    print(tabulate(ranked[display_columns], headers="keys", tablefmt="github", showindex=False, floatfmt=".2f"))
    print("\nSTRATEGIC THEME ALLOCATION (% OF CONFIDENCE-ADJUSTED VALUE)")
    print(tabulate(engine.get_theme_allocation().items(), headers=["Theme", "Allocation %"], tablefmt="github", floatfmt=".2f"))
    print("\n45-POINT SPRINT CAPACITY CUTOFF")
    selected = ranked.loc[ranked["within_sprint_capacity"], ["feature_id", "title", "effort_story_points"]]
    print(tabulate(selected, headers="keys", tablefmt="github", showindex=False, floatfmt=".2f"))


if __name__ == "__main__":
    main()
