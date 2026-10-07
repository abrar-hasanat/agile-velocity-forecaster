# Agile Velocity Forecaster

A Python release-planning tool that samples completed sprint velocities to estimate when a backlog might finish. RICE scores support feature prioritization.

The included sprint records are synthetic. They demonstrate the workflow and are not evidence of results from a real delivery team. Forecast percentiles describe the simulation under its assumptions; they are not guarantees of delivery.

## Run

```bash
git clone https://github.com/abrar-hasanat/agile-velocity-forecaster.git
cd agile-velocity-forecaster
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py -b 200 -n 10000 -d 2026-12-18 -o mock_cache/demo_agile_cache.json
```

Python 3.11 or later is required. Use `python main.py -h` for CSV input and other options. Running without arguments starts the interactive workflow. If the default input is absent, the runner generates a synthetic fixture.

## Method

Each trial resamples completed sprint velocity until the backlog, including the scope buffer, is delivered. Whole-sprint percentiles summarize the resulting completion distribution. Zero-output sprints remain in the sample, since removing them would bias the forecast toward faster delivery.

RICE scores divide reach times impact times confidence by effort. Effort is expressed in story points here, so comparisons assume the same team's estimation scale. Use the scores as inputs to prioritization, not as an automatic roadmap.

The default PRD renderer formats the calculated results. An optional OpenAI editorial pass is available when an API key is configured. Review the forecast whenever scope or staffing changes.

## Web demonstration

[Open the dashboard](https://abrarhasanat.com/dashboards/agile-velocity). The browser uses its own synthetic history and capacity assumptions; it does not call this Python engine. Dates in the browser are scenario dates.

## Verification

Run the existing `test_velocity.py`, `test_monte_carlo.py`, `test_rice.py` and `test_prd.py` scripts from the repository root. Tests exercise the synthetic fixture and reporting output.

## License

MIT License.
