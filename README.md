# Agile Sprint Velocity & Probabilistic Capacity Forecaster

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Monte Carlo Engine](https://img.shields.io/badge/Forecasting-Monte%20Carlo-6A5ACD)
![PSM I Aligned](https://img.shields.io/badge/Agile-PSM%20I%20Aligned-009FDA)
![MIT License](https://img.shields.io/badge/License-MIT-green)

**Agile Sprint Velocity & Probabilistic Capacity Forecaster** turns sprint history into a transparent, evidence-based release plan: delivery confidence, capacity-aware feature choices, and an executive-ready risk narrative. Rather than promising a single deterministic date, it uses empirical velocity distributions to make uncertainty explicit and support better product, engineering, and board-level decisions.

## The Business Problem

Traditional sprint and release plans often divide remaining story points by an assumed average velocity. That deterministic approach produces one apparently precise date while hiding the variation that actually drives missed commitments: changing scope, defects, blocked work, uneven cycle times, and the natural variability of team delivery.

This platform takes an **empirical forecasting** approach. It measures the team’s historical completed points, resamples those outcomes in 10,000 future delivery scenarios, and reports calendar milestones at chosen confidence levels. Product leaders can then operate to P80 for a normal commitment, reserve P90 for high-confidence executive milestones, and connect funded work to RICE-ranked value rather than intuition alone.

## System Architecture

```text
 ┌──────────────────────────┐
 │ Jira / Linear CSV Export │
 │ tickets, points, flow    │
 └────────────┬─────────────┘
              │
              ▼
 ┌──────────────────────────┐
 │ SprintVelocityEngine     │
 │ velocity • focus • flow  │
 │ quality • anomaly flags  │
 └────────────┬─────────────┘
              │ historical completed points
              ▼
 ┌──────────────────────────┐
 │ 10,000-Trial Monte Carlo │
 │ Release Simulator         │
 │ P50 • P80 • P90 • P95     │
 └────────────┬─────────────┘
              │ capacity and confidence
              ├────────────────────────────┐
              ▼                            ▼
 ┌──────────────────────────┐  ┌──────────────────────────┐
 │ RICE Prioritization      │  │ Delivery Risk Register   │
 │ value • effort • themes  │  │ DMAIC mitigations        │
 └────────────┬─────────────┘  └────────────┬─────────────┘
              │                              │
              └──────────────┬───────────────┘
                             ▼
              ┌──────────────────────────┐
              │ ExecutivePRDSynthesizer  │
              │ PRD • roadmap • payload  │
              └──────────────────────────┘
```

## Key Capabilities

| Capability | Decision supported | Primary output |
| --- | --- | --- |
| Sprint delivery analytics | Is delivery capacity healthy and predictable? | Commitment reliability, bug-to-feature ratio, cycle-time percentiles, focus factor |
| Delivery anomaly detection | Where should the team intervene? | Scope-creep, chronic under-delivery, and quality-regression flags |
| Probabilistic forecasting | What date can leadership responsibly commit to? | P50/P80/P90/P95 sprint and calendar milestones |
| RICE portfolio ranking | What should fit in the next sprint or release? | Ranked features, strategic quadrant, capacity cutoff, theme allocation |
| Executive synthesis | How do we turn data into a decision narrative? | Markdown PRD, DMAIC risk register, JSON dashboard payload |

### Rolling Velocity and Focus Factor

For sprint (t), completed story points are the observed velocity (V_t). The trailing three-sprint velocity is:

$$
\overline{V}_{3,t} = \frac{V_t + V_{t-1} + V_{t-2}}{3}
$$

Use it as the current capacity signal, not a guarantee. The engine also reports the expanding historical average to give leaders the broader baseline.

Focus factor connects completed value to the team’s available engineering time:

$$
\text{Focus Factor} =
\frac{\sum \text{Completed Story Points}}
{\text{Engineering Team Size} \times \text{Working Days per Sprint} \times \text{Sprint Count}}
$$

This is a planning indicator—completed points per available engineering day—not a productivity score for individuals.

### Monte Carlo Delivery Confidence

The simulator expands the remaining backlog by an optional scope-creep buffer (15% by default):

$$
\text{Target Scope} = \text{Remaining Backlog} \times (1 + \text{Scope Buffer})
$$

For each of 10,000 trials, it samples a historical completed-point velocity **with replacement** until cumulative delivery meets target scope. Let (S_i) be the sprint count for trial (i). The P50, P80, and P90 milestones are conservative whole-sprint quantiles:

$$
P_q = \operatorname{Quantile}_{q}(S_1, S_2, \ldots, S_{10000})
\quad \text{using the next whole sprint at or above } q
$$

| Milestone | Recommended interpretation |
| --- | --- |
| **P50** | Median / aggressive planning case; half of simulated scenarios finish by this point. |
| **P80** | Standard product-management commitment; use for the operating release plan. |
| **P90** | High-confidence executive or contractual planning case. |
| **P95** | Defensive contingency view for material external dependencies or risk exposure. |

### RICE Prioritization and Strategic Quadrants

Each candidate feature uses the standard RICE framework:

$$
\text{RICE Score} = \frac{\text{Reach} \times \text{Impact} \times \text{Confidence}}{\text{Effort (Story Points)}}
$$

The dashboard-friendly normalized score scales the highest candidate to 100:

$$
\text{Normalized RICE} = \frac{\text{Feature RICE}}{\max(\text{RICE})} \times 100
$$

Quadrants are calculated relative to the supplied portfolio’s median opportunity ((\text{Reach} \times \text{Impact})) and median effort:

| | **Low effort** | **High effort** |
| --- | --- | --- |
| **High impact / reach** | **Quick Win / High ROI** — protect first | **Strategic Bet** — fund with milestones and dependency ownership |
| **Low impact / reach** | **Low-Hanging Fruit** — fit opportunistically | **Resource Trap / Deprioritize** — challenge before funding |

The capacity cutoff follows the descending RICE ranking and marks the highest-ranked sequence whose cumulative effort fits the selected sprint capacity.

## Quickstart

### Prerequisites

* Python **3.11** or later.
* A virtual environment is recommended.
* No OpenAI key is required: the executive PRD has a deterministic local renderer. Set `OPENAI_API_KEY` only when an optional `gpt-4o-mini` editorial pass is desired.

```bash
git clone <your-fork-or-repository-url>
cd agile-velocity-forecaster
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

### Run the interactive experience

Running without flags opens a three-option prompt to analyze the default history, supply a custom export, or change the remaining backlog.

```bash
python main.py
```

If the default `data/historical_sprints.csv` fixture is missing, the runner creates the deterministic 12-sprint synthetic history automatically.

### Run a standard forecast non-interactively

```bash
python main.py \
  --backlog 200 \
  --trials 10000 \
  --target-date 2026-12-18 \
  --output mock_cache/demo_agile_cache.json \
  --save-prd mock_cache/executive_prd.md
```

### Analyze a custom Jira or Linear export

Your CSV must include the required issue-level fields: `ticket_id`, `sprint_id`, `sprint_name`, `story_points_committed`, `story_points_completed`, `issue_type`, `cycle_time_days`, `assignee`, `status`, `priority`, and `epic_name`.

```bash
python main.py \
  --csv /path/to/jira_sprint_history.csv \
  --backlog 320 \
  --trials 25000 \
  --target-date 2027-03-31 \
  --output mock_cache/customer_release_forecast.json \
  --save-prd mock_cache/customer_release_prd.md
```

### CLI reference

| Flag | Purpose | Default |
| --- | --- | --- |
| `--csv`, `-c` | Historical Jira/Linear sprint export | `data/historical_sprints.csv` |
| `--backlog`, `-b` | Remaining scope in story points | `200` |
| `--trials`, `-n` | Monte Carlo simulation count | `10000` |
| `--target-date`, `-d` | Stakeholder release date (`YYYY-MM-DD`) | Eight weeks from run date |
| `--output`, `-o` | JSON payload destination | `mock_cache/demo_agile_cache.json` |
| `--save-prd [PATH]` | Save the generated Markdown PRD; path is optional | `mock_cache/executive_prd.md` when supplied without a path |

## Sample Executive Output

The exact numbers depend on your historical sprint distribution and scoped backlog. The generated executive PRD follows this decision-ready format:

```markdown
# Product Requirement Document & Release Strategy: Agile Velocity Forecaster

## 1. Executive Summary & Target Milestone

**Decision requested:** align the release plan to the P80 forecast and fund only
the capacity-qualified RICE roadmap until the next sprint review. The modeled
release scope is **230 story points**, with a rolling delivery velocity of
**46.00 points per sprint** and a focus factor of **0.62 completed points per
engineering day**. The stakeholder target milestone is **2026-12-18**.

## 2. Probabilistic Monte Carlo Delivery Forecast

| Confidence milestone | Sprints required | Simulated completion confidence | Calendar completion milestone |
| --- | ---: | ---: | --- |
| P50 — Aggressive / median | 5 | 0.63 | 2026-10-30 |
| P80 — Standard PM commitment | 6 | 0.89 | 2026-11-13 |
| P90 — High-confidence executive SLA | 7 | 0.97 | 2026-11-27 |

## 4. Empirical Agile Risk Register & DMAIC Mitigation Matrix

| Delivery risk | Likely root cause | Severity | DMAIC / Lean-Agile counter-measure |
| --- | --- | --- | --- |
| High Scope Creep: 32% of initial scope was added mid-sprint. | Uncontrolled mid-sprint demand and weak change triage | Critical | Define a change policy; measure added points daily; route additions to the next sprint unless equivalent scope is traded. |
| Chronic Under-Delivery: reliability was below 75% for two or more sprints. | Over-commitment, unplanned work, or persistent flow blockers | Critical | Measure reliability and blocked time; improve WIP limits and plan from the trailing velocity distribution. |
```

## Delivery Governance Guidance

* Treat P80 as the default planning commitment and communicate P50/P90 alongside it so stakeholders understand both upside and risk.
* Re-run the forecast after a material scope change, a major staffing change, or two consecutive commitment-reliability breaches.
* Protect capacity-qualified Quick Wins first; require explicit outcome hypotheses and dependency owners for Strategic Bets.
* Review scope additions, blocked work, cycle-time P95, quality ratio, and forecast confidence in every sprint review.

## License

MIT License.
