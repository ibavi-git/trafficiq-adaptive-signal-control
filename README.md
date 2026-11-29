# TrafficIQ — Explainable Adaptive Traffic Signal Control

An explainable adaptive traffic-signal control system for a 4-way intersection, combining computer-vision perception, a real SUMO + TraCI microscopic digital twin, a safety-enforced adaptive signal controller, and Vision Transformer (ViT) + Grad-CAM visual explanations.

## Current Milestone Status

- **M0 (Setup & Hello-SUMO):** Project skeleton, virtual environment, 4-way 2-lane SUMO intersection network (`simulation/nets/`), and passing 60-second headless smoke test (`tests/test_sumo_smoke.py`).
- **M1 (Signal Controllers & Safety Tests):** Fixed-time and rule-based adaptive controllers in `controllers/`, with shared yellow/all-red safety transitions.
- **M2A (SUMO Closed Loop):** Deterministic demand generation and TraCI-driven runs with controller decision logs and trip information.
- **M2B (Fixed vs Adaptive Benchmark):** Separate tuning/evaluation seeds, trip and queue metrics, CSV/PNG results, and a markdown comparison.

*(Milestones M2–M7 are planned in [docs/PLAN.md](docs/PLAN.md) and not implemented yet.)*

## Setup (Windows + Python 3.13 + SUMO)

1. Install **Eclipse SUMO** (tested with SUMO `1.28.0`) and ensure `SUMO_HOME` and `sumo`/`netconvert` are on `PATH`.
2. Create and activate the virtual environment (or activate the existing one):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Run the M0 smoke test:
   ```powershell
   python -m pytest tests/test_sumo_smoke.py -v
   ```
4. Run the M1 safety tests:
   ```powershell
   python -m pytest tests/test_signal_safety.py -v
   ```
5. Run the M2A closed-loop tests:
   ```powershell
   python -m pytest tests/test_closed_loop.py -v
   ```
6. Run the benchmark tests and the full 900-second-per-run benchmark:
   ```powershell
   python -m pytest tests/test_benchmark.py -v
   python -m evaluation.run_benchmark
   ```
   Results are written to `outputs/benchmark/`. Tuning seeds 1-3 are excluded from evaluation results; evaluation uses seeds 100-109.

## Watch the 4-Way Intersection in `sumo-gui`

From `D:\mini projects\trafficiq`:

```powershell
sumo-gui -c simulation/nets/hello_sumo.sumocfg
```

Click the green **Play** button (or press `Space`) and adjust the **Delay (ms)** slider (for example `100` ms) to watch vehicles arrive from all four arms, queue at red lights, and clear through the 2-phase signal (`NS` green → yellow → all-red → `EW` green → yellow → all-red).

## Credits & Attribution

- Inspired at a high-level conceptual level by [`akhil-codec/TrafficSENSE`](https://github.com/akhil-codec/TrafficSENSE) (idea-level inspiration only, e.g., 4-approach ROI calibration and human-readable signal reason strings). **No code was copied** from TrafficSENSE; all modules here are written from scratch or adapted from the author's own earlier `TrafficIQ` prototype.
- Built for B.Tech CSBS coursework.
