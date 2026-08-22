# Agile Sprint Velocity and Probabilistic Capacity Forecaster

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Monte Carlo Engine](https://img.shields.io/badge/Forecasting-Monte%20Carlo-6A5ACD)
![PSM I Aligned](https://img.shields.io/badge/Agile-PSM%20I%20Aligned-009FDA)
![MIT License](https://img.shields.io/badge/License-MIT-green)

This project turns completed sprint history into a capacity-aware release forecast. It uses observed velocity rather than a single assumed average, making delivery uncertainty explicit.

## Scope and specifications

This repository implements the Agile Velocity capability.

* **Simulation:** 10,000 Monte Carlo trials sample completed sprint velocities with replacement.
* **Release milestones:** P50, P80, and P90 report whole-sprint completion targets. P80 is the operating commitment and P90 is the high-confidence milestone.
* **Prioritization:** RICE ranks features by reach, impact, confidence, and effort.
* **Delivery metrics:** sprint reliability, cycle-time percentiles, focus factor, and anomaly flags support forecast review.

## Method

For each trial, the simulator samples historical completed-point velocity until the buffered scope is complete. The target scope is:

$$
\text{Target Scope} = \text{Remaining Backlog} \times (1 + \text{Scope Buffer})
$$

The P50, P80, and P90 milestones use conservative whole-sprint quantiles. RICE scores each candidate feature as:

$$
\text{RICE Score} = \frac{\text{Reach} \times \text{Impact} \times \text{Confidence}}{\text{Effort (Story Points)}}
$$

## Quickstart

Prerequisites:

* Python 3.11 or later.
* A virtual environment is recommended.
* The default PRD renderer does not require an API key.

```bash
git clone <your-fork-or-repository-url>
cd agile-velocity-forecaster
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Run the interactive workflow:

```bash
python main.py
```

Run the default forecast non-interactively with the short CLI options:

```bash
python main.py -b 200 -n 10000 -d 2026-12-18 -o mock_cache/demo_agile_cache.json
```

The runner creates the deterministic 12-sprint fixture when the default CSV is absent. Run `python main.py -h` for the complete CLI reference, including the optional PRD output setting.

## Review guidance

* Use P80 for the release plan and communicate P50 and P90 with it.
* Re-run the forecast after a material scope or staffing change.
* Fund capacity-qualified RICE items first.
* Review scope additions, blocked work, cycle-time P95, quality ratio, and forecast confidence at each sprint review.

## License

MIT License.
