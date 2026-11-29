# Explainable Adaptive Traffic Signal Control — Analysis & Beginner Plan

> **Scope:** Analysis of `D:\reference\TrafficSENSE` (read-only), reuse audit of `D:\mini-project\TrafficIQ` (your own earlier project), and a step-by-step architecture, dataset, simulator, and learning plan for your new project at `D:\mini projects\trafficiq`.
>
> **Important Legal & Academic Integrity Note:** `D:\reference\TrafficSENSE` has **no license file** and is a fork/clone of `akhil-codec/TrafficSENSE`. Do **not** copy any code from it. Use this document strictly to borrow high-level ideas, write 100% original implementations, and credit the upstream author in your `README.md`.

---

## A. Deep Analysis of TrafficSENSE (`D:\reference\TrafficSENSE`)

### 1. Upstream, Authorship, and License Status

Verified directly from `D:\reference\TrafficSENSE\.git\config`, `.git\logs\HEAD`, and commit history (`git --git-dir=... log`):

| Item | Verified Finding |
|---|---|
| **Configured Remote (`origin`)** | `https://github.com/ibavi-git/TrafficSENSE.git` (`.git/config`, lines 8–10) |
| **Local Clone Metadata** | Cloned from `ibavi-git/TrafficSENSE.git` by `Bavitha <sbavitha2007@gmail.com>` (`.git/logs/HEAD`) |
| **Commit Authors in History** | All 12 project commits (`f64b337` on 2026-06-08 through `80dde3e` on 2026-07-10) are authored by `akhil-codec` / `Akhil Sebastian` / `Akhil` (`247409096+akhil-codec@users.noreply.github.com`, `akhilseb05@gmail.com`). |
| **GitHub Fork Relationship** | Locally consistent with `ibavi-git/TrafficSENSE` being a fork of `akhil-codec/TrafficSENSE`; exact GitHub fork metadata online is **unverified** (no network check performed on GitHub). |
| **License Status** | **No `LICENSE` file exists** anywhere in the repo, and `README.md` contains no license section. Under default copyright, all rights remain with the author — **do not copy code**. |

---

### 2. File & Module Map

| File / Folder | One-Line Purpose |
|---|---|
| `Inputs/roi_calibrator.py` | Tkinter + OpenCV GUI (`ROICalibratorApp`) for clicking 4-corner road/approach/junction polygons and saving `traffic_config.json`. |
| `Inputs/{Divided,Intersection,Straight}/traffic_config.json` | Sample calibrated JSON configs storing video path, `roi_mode`, lane counts/lengths, and pixel quad coordinates. |
| `traffic_monitor.py` | Monolithic main script (~1,771 lines): runs dual YOLOv8 models + ByteTrack, perspective transform, speed/lane-crossing/risk math, linear-regression forecasting, adaptive signal updates, annotated MP4/CSVs, and writes live state JSON. |
| `adaptive_signal.py` | Signal state dataclasses (`LaneStats`, `SignalPhase`, `LaneSignalState`, `ApproachSignalState`), two controllers (`AdaptiveSignalController`, `IntersectionSignalController`), and OpenCV HUD painters. |
| `app.py` | Streamlit dashboard (~1,160 lines): boots a placeholder SUMO subprocess once, polls `/dev/shm/live_state.json` and `current_frame.jpg`, and draws an SVG top-down view (`render_digital_twin_svg`). |
| `best.pt` | Pretrained custom YOLOv8 weights for emergency classes (`0=Ambulance`, `1=Fire Truck`, `2=Police Vehicle`); training code/dataset are absent (**unverified**). |
| `assets/*.png` | Top-down PNG sprites (`car_icon_1..4.png`, `truck_icon_1..2.png`, `bus_icon.png`, `firetruck_icon.png`) embedded as base64 in `app.py`. |
| `cognitive_traffic_intelligence.ipynb` | 5-cell Google Colab launcher notebook mounting Drive, installing dependencies + SUMO (`apt-get`), and starting `traffic_monitor.py` + `app.py`. |
| `Performance metrics evaluation/Prediction Evaluation/validate_prediction.py` | Offline script (`validate_predictions`) comparing `pred_vehicles_5s` and `pred_risk_score_5s` in `frame_metrics.csv` against actuals 5s later (MAE/RMSE). |
| `Performance metrics evaluation/Speed Evaluation/evaluate_speed.py` | Offline script comparing median estimated `track_id == 1` speeds against 12 hardcoded VS13 cruise-control ground-truth speeds (MAE/MAPE/RMSE). |
| `Performance metrics evaluation/Speed Evaluation/README.md` | Documentation for the VS13 speed benchmark evaluation. |
| `Outputs/{Straight,Divided,Intersection}/*` | Pre-generated demo videos (`output.mp4`, `*_digital_twin.mp4`), CSVs (`frame_metrics.csv`, `vehicle_speeds.csv`, `vehicle_speed_summary.csv`), and `emergency_activation_log.txt`. |
| `README.md` | Project overview, setup guide, Colab instructions, formulas, and architecture claims. |

---

### 3. Actual Data Flow (Video Frame → Signal Output → Dashboard)

```
[Video Frame] ──► traffic_monitor.py (__main__ loop)
                    │
                    ├─► YOLO(yolov8x.pt) + sv.PolygonZone(s) + sv.ByteTrack
                    │     └─► Vehicle boxes + track IDs (cars, motorcycles, buses, trucks)
                    │
                    ├─► YOLO(best.pt @ 640px)
                    │     └─► Spatial center-in-box match (lines 1074-1085)
                    │         └─► Sticky emergency relabel in track_classes[tid]
                    │
                    ├─► Perspective Transform (ViewTransformer / DividedRoadTransformer /
                    │     IntersectionTransformer / JunctionTransformer)
                    │     └─► (rw_x, rw_y), lane_index, speed_kmh, lane_crossing, risk_score
                    │     └─► np.polyfit over 10s rolling buffer -> +5s density & risk forecast
                    │
                    ├─► Bucket LaneStats per lane or per N/S/E/W approach (excluding "junction")
                    │     │
                    │     ▼
                    │   adaptive_signal.py:
                    │     signal_controller.update(frame_idx, lane_stats_list)
                    │     ├─► Emergency override? -> signal_controller.force_green(...)
                    │     └─► Else if heaviest=="high" & RED? -> force_green(heaviest)
                    │
                    ├─► Writes output.mp4 + CSVs + emergency_activation_log.txt
                    │
                    ├─► Writes current_frame.jpg  (disk)
                    └─► Writes /dev/shm/live_state.json  (Linux RAM-disk; fails silently on Windows)
                              │
                              │  (one-way polling every 1.0s via @st.fragment)
                              ▼
                        app.py (Streamlit)
                          ├─► Startup ONLY: verify_sumo_assets() -> netconvert -> traci.start(["sumo", ...])
                          │     [DEAD END: SUMO never receives vehicles, steps, or signal phases!]
                          └─► render_digital_twin_svg() draws vehicles at raw (x, y) from live_state.json
```

---

### 4. Implemented vs. Stubbed vs. Only Claimed

| Feature | Status | Code Evidence (File & Function / Line) |
|---|---|---|
| **ROI Calibration GUI** | **Implemented** | `Inputs/roi_calibrator.py`: `ROICalibratorApp.start_calibration` (line 89), `draw_polygon_opencv` (line 173). Saves `traffic_config.json`. |
| **YOLOv8 + ByteTrack + Dual Emergency Upgrade** | **Implemented** (but weights provenance **unverified**) | `traffic_monitor.py`: standard `YOLO(MODEL_NAME)` + `sv.ByteTrack` (lines 864, 987, 1043–1064) + `YOLO(EMERGENCY_MODEL_PATH)` (lines 867, 1067–1085). No training script or dataset config for `best.pt` is in the repo (**unverified**). |
| **Perspective Transform, Speed, Lane Crossings** | **Implemented** | `traffic_monitor.py`: `_orient_source_quad` (line 150), `ViewTransformer` (line 390), `IntersectionTransformer` (line 404), `JunctionTransformer` (line 642), `DividedRoadTransformer` (line 730), `assign_lane_index` (line 367). |
| **Short-Horizon Density & Risk Forecasting** | **Implemented** (simple linear extrapolation) | `traffic_monitor.py` lines 1311–1340 use `np.polyfit(..., 1)` over a 10s rolling deque to extrapolate `+5s` ahead. |
| **Rule-Based Adaptive Signal Controller** | **Implemented** (OpenCV overlay only; no hardware/sim loop) | `adaptive_signal.py`: `AdaptiveSignalController` (line 89), `IntersectionSignalController` (line 270), `_compute_adaptive_green` (line 225), `force_green` (lines 154, 364). |
| **SUMO / TraCI Digital Twin Physics** | **Stubbed / Smoke-and-Mirrors** | `README.md` (lines 3, 47, 468) and `app.py` (line 300: `"MICROSCOPIC PHYSICS SIMULATION · TraCI BIDIRECTIONAL SYNC LAYER"`) claim TraCI-backed physics. In `app.py`, `verify_sumo_assets()` (lines 256–274) builds a dummy 1-edge 6-lane straight road (`twin.nod.xml`, `twin.edg.xml`) and lines 276–288 call `traci.start(...)` **once**. There are **zero** calls to `traci.simulationStep()`, `traci.vehicle.*`, or `traci.trafficlight.*` anywhere in the repo. `app.py` lines 239–240 even admit it is *"only a bootstrap scaffold for TraCI and isn't what renders the visible twin"*. |
| **Bidirectional Twin Sync** | **Only Claimed** | `traffic_monitor.py` writes `/dev/shm/live_state.json` (line 1609) and `app.py` reads it (line 1061). Nothing ever flows from `app.py` or SUMO back to `traffic_monitor.py`. |
| **Windows Compatibility of Live Twin** | **Broken out-of-the-box** | `traffic_monitor.py` hardcodes Colab paths (`/content/drive/MyDrive/Traffic_week4/...`, lines 29, 49) and `/dev/shm/live_state.json` (line 1609, wrapped in `except Exception: pass` on lines 1611–1612). On Windows, `/dev/shm/` does not exist, so live telemetry silently stops writing. |
| **Signal Performance Evaluation (Fixed vs Adaptive)** | **Not Implemented** | `Performance metrics evaluation/` only evaluates speed vs VS13 (`evaluate_speed.py`) and 5s linear extrapolation (`validate_prediction.py`). No wait time, queue length, or throughput comparison exists. |

#### Direct Answer: Does TrafficSENSE simulate vehicles in SUMO or react to signals? Is there another simulator?
- **No.** TrafficSENSE's SUMO instance sits completely idle after `traci.start()`. No vehicles are spawned in SUMO, no car-following physics run, and signal phase decisions from `adaptive_signal.py` are **never** sent to SUMO.
- **No other simulator exists** in the codebase. `render_digital_twin_svg()` in `app.py` (line 438) is purely a telemetry visualizer that plots the camera detections' homography-mapped `(x, y)` coordinates onto an SVG canvas.

---

### 5. Adaptive Signal Logic in Detail (`adaptive_signal.py` & `traffic_monitor.py`)

1. **Green Time Formula** (`adaptive_signal.py`, `_compute_adaptive_green` lines 225–248 and `AdaptiveSignalController._compute_green` lines 164–189):
   $$\text{green} = \text{clip}\big(\text{BASE\_GREEN\_SEC} + \text{DENSITY\_WEIGHT} \cdot \max(0, \text{count} - \text{LOW\_DENSITY\_THRESH}) + \text{SPEED\_VAR\_WEIGHT} \cdot \sigma_{\text{speed}} + \text{CONGESTION\_BONUS}[\text{level}],\; \text{MIN\_GREEN\_SEC},\; \text{MAX\_GREEN\_SEC}\big)$$
   *Note a discrepancy between docs and code:* `README.md` (lines 260–271) documents `BASE_GREEN_SEC=20.0`, `MIN_GREEN_SEC=8.0`, `YELLOW_SEC=3.0`, `DENSITY_WEIGHT=1.5`, `SPEED_VAR_WEIGHT=0.4`, `LOW_DENSITY_THRESH=3`. The actual constants in `adaptive_signal.py` (lines 10–23) are:
   - `BASE_GREEN_SEC = 10.0`, `BASE_RED_SEC = 10.0`, `MIN_GREEN_SEC = 5.0`, `MAX_GREEN_SEC = 60.0`, `YELLOW_SEC = 2.0`
   - `DENSITY_WEIGHT = 0.5`, `SPEED_VAR_WEIGHT = 0.2`, `LOW_DENSITY_THRESH = 5`, `CONGESTION_BONUS = {"low": 0, "medium": 8, "high": 20}`.
   - In `traffic_monitor.py` (lines 1445–1450), per-approach `congestion_level` is `"low"` (`< 5` vehicles), `"medium"` (`5–9`), or `"high"` (`>= 10`).

2. **Ring & Phase Order**:
   - **Straight / Divided (`AdaptiveSignalController`, lines 89–203):** Gives **every lane** its own independent `GREEN → YELLOW → RED → GREEN` timer staggered at startup (`offset = lane_id * cycle_offset_sec`). Lanes are not conflict-interlocked.
   - **Intersection (`IntersectionSignalController`, lines 270–406):** Single-ring fixed clockwise order `APPROACH_COMPASS_ORDER = ["west", "north", "east", "south"]` (line 222), starting with `west` `GREEN` (line 306–307) and skipping uncalibrated arms. Exactly one approach is `GREEN → YELLOW` while all others are `RED`.
   - **Missing safety intervals:** There is **no All-Red clearance phase** anywhere in `adaptive_signal.py` (`GREEN → YELLOW → next GREEN` immediately).

3. **Min/Max Green & Starvation**:
   - Green is clamped to `[5.0s, 60.0s]` in code.
   - There is **no explicit starvation timer** tracking how long an approach has waited on RED (only the 60s green cap on the active approach). Worse, an override can jump straight back to another approach repeatedly.

4. **Emergency & Congestion Overrides (`traffic_monitor.py`, lines 1520–1549)**:
   - **Emergency priority (lines 1521–1542):** If any tracked vehicle's sticky class is in `EMERGENCY_CLASSES`, `force_green()` immediately sets `self.active_index` to that approach and replaces `self.active_phase = SignalPhase("GREEN", dur)` (`adaptive_signal.py` lines 364–373). **Bug/safety flaw:** It skips yellow and all-red clearance entirely (instant green-to-green jump), and calling `force_green()` every frame while the vehicle remains in the approach resets `elapsed_sec = 0.0` every frame until it leaves!
   - **High-congestion fallback (lines 1545–1549):** If no emergency vehicle is active, it picks `heaviest = max(lane_stats_list, key=lambda s: s.vehicle_count)` and, if `heaviest.congestion_level == "high"` and its light is `"RED"`, calls `force_green(heaviest.lane_id)` — again bypassing yellow/all-red clearance!

---

### 6. Borrow-the-Idea / Reimplement / Skip Table

*(Zero code copying — ideas only, implemented cleanly from scratch or reused from your own `TrafficIQ`)*

| Concept from TrafficSENSE | Verdict | Why & How to Handle It |
|---|---|---|
| 4-point interactive ROI polygon calibration (`roi_calibrator.py`) | **Borrow the idea** | Clicking 4 corners per N/S/E/W approach + junction box on frame 1 is far nicer than hand-typing normalized coordinates. Build a clean calibration helper (or web canvas clicker in React) saving normalized coordinates like `TrafficIQ`'s `ApproachRegions`. |
| Sticky class upgrade for rare vehicles (`traffic_monitor.py`) | **Borrow the idea** (later) | Keeping a rare-class detection (e.g., ambulance or auto-rickshaw) locked onto a ByteTrack ID avoids frame-to-frame label flicker. Better yet, train **one** YOLO model that includes Indian classes + emergency vehicles later instead of running two models on CPU. |
| Human-readable `reason` string per signal decision (`adaptive_signal.py`) | **Borrow & upgrade** | TrafficSENSE puts short strings like `"+8s medium-cong"` on the video HUD. Upgrade this to a structured JSON `DecisionExplanation` object (inputs, scores, rule fired, green bounds, Grad-CAM image) — which you already started in `TrafficIQ/backend/controller/signal_controller.py`. |
| SVG top-down digital twin (`app.py`) | **Reimplement properly** | TrafficSENSE's SVG only replays camera coordinates. In your project, drive vehicle positions and traffic lights from **real SUMO/TraCI simulation steps** (`traci.vehicle.getPosition`, `traci.trafficlight.getRedYellowGreenState`) and render them in React (`IntersectionTwin`). |
| `IntersectionSignalController` single-ring phase logic | **Reimplement cleanly** | Fix the major safety bugs: use standard compatible phases (`north_south` vs `east_west`) or protected 4-phase, enforce **yellow + all-red clearance** before every phase switch (even emergencies), and enforce a **starvation guard**. (Your `TrafficIQ` `signal_controller.py` already does this much better!) |
| Dual `yolov8x.pt` + `best.pt` inference loop | **Skip** | `yolov8x.pt` at 960px + a second YOLO pass is way too heavy for beginners/CPU. Use `yolov8n.pt` or `yolov8s.pt` (640px). |
| Placeholder SUMO bootstrap (`verify_sumo_assets`) | **Skip** | Starting SUMO just to show a green `"SUMO ENGINE ONLINE"` pill without simulating cars is misleading. Run a real 4-way SUMO intersection with real `.rou.xml` traffic. |
| Linear regression (`np.polyfit`) 5s forecasting & `/dev/shm/` IPC | **Skip** | Extrapolating queue counts linearly over 10s breaks during signal transitions, and `/dev/shm/` doesn't work on Windows. Use FastAPI WebSockets + real arrival/queue metrics. |
| `straight` / `divided` road modes & speed-limit/lane-crossing alerts | **Skip** | Out of scope for your 4-way adaptive signal + XAI + digital twin goal. |

---

## B. Recommended Control Approach

### 1. Comparison for Your Situation

| Criterion | 1. Rule-Based Adaptive (Weighted Score + Bounds) | 2. Actuated / Max-Pressure Style | 3. Reinforcement Learning (DQN / PPO via `sumo-rl`) |
|---|---|---|---|
| **Beginner Difficulty** | **Low** — plain Python `if/else` + weighted arithmetic. | **Low–Medium** — clean queuing theory (`pressure = q_in - q_out`, gap-out/min-green). | **High** — reward shaping, state normalization, hyperparameter tuning, unstable training. |
| **Development Time** | ~2–4 days (already designed in your TrafficIQ). | ~2–3 days on top of rule-based. | ~2–3 weeks to train, debug, and validate properly. |
| **Explainability** | **Native & Exact** — every decision comes directly from a formula and explicit rule priorities (Emergency → Starvation → Score). | **High** — directly explains *"NS pressure (+9) > EW pressure (+2)"*. | **Low (Black Box)** — neural network weights are opaque; requires post-hoc approximations (SHAP, saliency, or decision trees). |
| **Reliability in Demo** | 100% deterministic; guaranteed safe min/max green, yellow, all-red, and no starvation. | Deterministic; needs max-green cap to prevent starvation under heavy saturation. | Can learn degenerate policies (e.g. starving a minor road) unless reward & action masking are carefully engineered. |
| **Research / Evaluation Value** | Strong baseline vs Fixed-Time when tuned well. | Very strong classical traffic-engineering baseline (provably throughput-optimal in networks). | Strong academic talking point *only if* it beats Fixed-Time and Rule-Based fairly on unseen seeds. |

### 2. Recommendation & Build Order

1. **Build First (Core MVP): Rule-Based Adaptive Controller** (2 compatible straight-through phases: `north_south` and `east_west`, with configurable `min_green`, `max_green`, `yellow`, `all_red`, `starvation_threshold`, and `emergency_priority`).
   - Why: You already have a tested specification for this in `D:\mini-project\TrafficIQ\backend\controller\signal_controller.py`. It guarantees every single signal decision is 100% inspectable, safe (always clears yellow → all-red before switching), and fast to connect to SUMO.
2. **Add Second (Easy Bonus Comparison, ~1 day): Gap-Out / Max-Pressure Variant**.
   - Once SUMO + evaluation scripts work, adding a Max-Pressure controller (`score(phase) = sum(halting_vehicles_in_phase)`) gives you **three** curves on your evaluation chart (Fixed-Time vs. Rule-Based Adaptive vs. Max-Pressure) for ~40 lines of Python.
3. **Treat RL (DQN / PPO) Strictly as an Optional Stretch Goal**.
   - **Go / No-Go Criteria for adding RL:** Add RL *only if* ALL of the following are true:
     1. Perception + Grad-CAM + SUMO digital twin + Rule-Based vs Fixed-Time evaluation + React WebSocket dashboard are **100% complete and tested**.
     2. You have **at least 2 full weeks** remaining before submission.
     3. You can run 50k–100k simulation steps headless in `< 30 minutes` on your machine (`sumo` without GUI) and evaluate on **held-out random seeds** not seen during training.

### 3. How Each Option Integrates with Grad-CAM & Reason Strings

A key trap to avoid (your own `TrafficIQ` `ai-core/xai/gradcam.py` line 29–32 warns about this!): **Grad-CAM explains what the vision model saw in the camera frame — it does NOT explain the signal controller's math.** Make that two-layer explainability your signature strength:

- **Layer 1 — Visual Perception Explanation (Grad-CAM + Detections):**
  - Shows *where* in the intersection camera frame the ViT scene model focused (e.g. highlighting the dense queue on the North approach or rain/glare occlusion) alongside YOLO's per-approach vehicle/queue boxes.
- **Layer 2 — Control Decision Explanation (Structured JSON + Reason String):**
  - **Rule-Based Adaptive:** Exact input table per approach (`count`, `queue`, `wait_s`, `arrival_rate`), exact phase scores (`NS = 18.4 vs EW = 7.2`), exact rule fired (`"Higher weighted demand"`, `"Starvation guard"`, `"Min-green hold"`, or `"Emergency override"`), and computed green duration (`28s` clamped within `[10s, 60s]`).
  - **Max-Pressure:** Exact incoming vs downstream queue counts and pressure difference (`"NS pressure 11 > EW pressure 4; extending green to 32s"`).
  - **RL (if added):** Policy outputs an action (`keep` or `switch`) + action probabilities/Q-values (e.g., `Q(switch)=0.82, Q(keep)=0.41`), paired with either feature-perturbation / SHAP attribution over the compact state vector `[q_N, q_S, q_E, q_W, wait_N, ..., elapsed]` OR a distilled human-readable rule summary (`"RL switched to EW because q_E+q_W=14 and wait_E=42s"`).

---

## C. Recommended Simulator

### 1. Simulator Comparison

| Option | Physics Realism | Windows Setup | Speed & Evaluation | Verdict |
|---|---|---|---|---|
| **SUMO + TraCI** (+ `sumo-rl` if RL) | **High** — car-following (Krauss/IDM), lane-changing, red-light stopping, junction conflict clearing, emission/wait logging. | **Already installed on your PC** (`SUMO 1.28.0` verified at `C:\Program Files (x86)\SUMO\`). | ~100–300 sim steps/sec over TraCI; built-in XML outputs (`tripinfo`, `summary`, `queue`). | **Recommended.** Standard in traffic engineering & academic papers. |
| **Pure-Python Point-Queue Simulator** (like `TrafficIQ/backend/controller/simulation.py`) | **Low** — vehicles teleport from queue at fixed headway; no spatial geometry, acceleration, or spillback. | Zero setup. | Instantaneous (~100k steps/sec). | Use only for unit tests of controller math, not as your digital twin. |
| **CityFlow / Custom Pygame** | CityFlow is fast for RL grids, weak on Windows & visualization; Pygame has toy physics unless coded from scratch. | CityFlow requires C++/Linux build or WSL; Pygame is easy but not standard. | CityFlow fast; Pygame manual. | **Skip.** SUMO already works natively on your machine. |

### 2. Honest View of SUMO + TraCI on Windows

- **Verified working on your system:** Eclipse SUMO `1.28.0` (`sumo.exe`, `netconvert.exe`), `SUMO_HOME=C:\Program Files (x86)\SUMO\`, and Python `import traci, sumolib` all succeeded during this analysis.
- **Real Windows caveats to plan around:**
  1. **TraCI socket overhead:** Standard `traci` communicates with `sumo.exe` over a local TCP socket. For a 10–15 minute simulation (`600–900` steps) in live WebSocket mode or 5-seed Fixed-vs-Adaptive evaluation, this takes only **2–5 seconds** headless — totally fine. It only feels slow during RL training (`100,000+` steps); `libsumo` avoids socket overhead, though `libsumo` on Windows does not support `sumo-gui` and can occasionally hit Windows DLL quirks.
  2. **Single-connection state in `traci`:** By default `traci.start(...)` uses a single global connection (`default`). If your FastAPI backend runs live WebSocket sessions or tests, pass unique labels (`traci.start(..., label=session_id)` and `conn = traci.getConnection(session_id)`) or run SUMO inside a dedicated worker subprocess/thread so connections don't collide.
  3. **Always run headless `sumo` (not `sumo-gui`) from FastAPI:** Render the live twin in your **React dashboard** over WebSocket rather than popping open a desktop `sumo-gui` window from the web server. Keep `sumo-gui` for local debugging and visually verifying your road network.

### 3. Building a Clean 4-Way Network

Create 4 tiny XML source files (or build visually in `netedit`) and compile with `netconvert`:
1. `intersection.nod.xml` — 5 nodes: center junction `(0, 0)` (type `traffic_light`) and 4 outer endpoints (`N` `(0, 150)`, `S` `(0, -150)`, `E` `(150, 0)`, `W` `(-150, 0)`), each 150 m long so realistic queues fit without clipping.
2. `intersection.edg.xml` — 8 directed edges (inbound + outbound on each arm, e.g., 2 lanes per direction, `speed="13.89"` i.e. 50 km/h).
3. `intersection.tll.xml` (optional explicit traffic-light program) — define 2-phase signal logic matching your controller:
   - Phase 0: `north_south` GREEN (`EW` RED)
   - Phase 1: `north_south` YELLOW
   - Phase 2: ALL-RED clearance
   - Phase 3: `east_west` GREEN (`NS` RED)
   - Phase 4: `east_west` YELLOW
   - Phase 5: ALL-RED clearance
4. Compile once: `netconvert --node-files=intersection.nod.xml --edge-files=intersection.edg.xml -o intersection.net.xml` (plus `--tllogic-files=intersection.tll.xml` if overriding default phases).

### 4. Seeding Demand from Real Video Counts

1. Run your perception pipeline (`YOLOv8 + ByteTrack`) on your Coimbatore (or sample) intersection clip for duration $T_{\text{vid}}$ seconds.
2. Count unique tracked vehicles crossing each approach's entry/stop-line region per class (`car`, `motorbike`, `auto_rickshaw`, `bus`, `truck`).
3. Convert to hourly arrival rate per approach & class:
   $$\lambda_{a, c} = \frac{\text{count}_{a,c}}{T_{\text{vid}}} \times 3600 \quad (\text{vehicles/hour})$$
4. Define Indian-realistic `vType` profiles in `routes.rou.xml` (e.g., `motorcycle` length `2.0m`, `auto_rickshaw` length `2.8m`, `car` `4.3m`, `bus` `11.0m`) and generate `<flow id="f_N_car" from="N_in" to="S_out" vehsPerHour="..." type="car" begin="0" end="900"/>` (with `vehsPerHour` or stochastic `probability`).
5. **Crucial transparency rule:** Clearly document in your report that turning split ratios (e.g. 70% straight, 15% left, 15% right) are assumed/configured unless measured per movement in the video.

### 5. Keeping Fixed-Time and Adaptive Runs Strictly Comparable

To make a fair, scientific comparison:
1. **Freeze the exact vehicle arrival schedule:** Pre-generate one route file (`demand_seed42.rou.xml`) using `randomTrips.py` / `duarouter` or a deterministic Python generator per seed (`seed in [42, 43, 44, 45, 46]`). Both controllers run on the **exact same `net.xml`, `rou.xml`, and `--seed`**!
2. **Enforce identical safety rules:** Both Fixed-Time and Adaptive must use the exact same `yellow_seconds` (e.g., 3s) and `all_red_seconds` (e.g., 1–2s). Never give Adaptive shorter clearance times to fake a speedup.
3. **Run warm-up + full drain or fixed window:** Evaluate across e.g. 900s (15 min) or 1,800s (30 min) across at least **3 demand regimes** (balanced low, balanced peak, and asymmetric rush hour where North/South is 3× East/West — where adaptive shines most).

### 6. Metrics to Log

Log from SUMO XML outputs (`--tripinfo-output`, `--summary-output`, `--queue-output`) and per-step TraCI queries:
- **Average Wait Time (s/vehicle):** Mean accumulated waiting time (`waitingTime` in `tripinfo.xml`).
- **Average Time Loss / Delay (s/vehicle):** Time spent below free-flow speed (`timeLoss` in `tripinfo.xml`).
- **Max / 95th-Percentile Wait Time (s):** Proves your starvation guard works (adaptive doesn't starve side streets).
- **Average & Peak Queue Length (vehicles and metres):** Per-approach halting count (`traci.lane.getLastStepHaltingNumber`).
- **Throughput (vehicles completed):** Total `ended` vehicles in `summary.xml` / simulation window.
- **Fairness / Starvation Trigger Count:** How many times the starvation guard or emergency override fired.

---

## D. Datasets (Verified Availability, Licenses, & Beginner Verdict)

### 1. Vehicle Detection Including Indian Vehicles (Autos, Rickshaws)

| Dataset | Size | License | Format | How You Would Use It | Worth It for a Beginner? |
|---|---|---|---|---|---|
| **IDD-Detection (India Driving Dataset)** — IIIT Hyderabad (`idd.insaan.iiit.ac.in`) | ~46,588 images (31,569 train / 10,225 val / 4,794 unlabeled test); **~22.8 GB** (IDD-117K ~72 GB). | Academic / non-commercial research (requires institutional email registration). | 1080p/720p images + JSON/XML boxes (convertible to YOLO); includes `autorickshaw`, `motorcycle`, `rider`, `car`, `bus`, `truck`. | Pretraining / fine-tuning YOLO on Indian vehicle appearance (`autorickshaw`, two-wheelers). **Caveat:** front-facing dashcam view, not elevated CCTV. | **Only a small subset** (or skip the 22.8 GB download if on slow internet/CPU). |
| **Roboflow Universe / Kaggle Indian Traffic & Auto-Rickshaw Exports** (e.g. *IRUVD* on Kaggle, *Auto Rickshaw* / Indian traffic datasets on Roboflow) | Typically 1,000–8,000 images (~100 MB–1.5 GB depending on export). | Mostly **CC BY 4.0** (verify each project card on Roboflow/Kaggle before use). | Ready-to-train **YOLOv8 `.txt` + `data.yaml`** with `rickshaw` / `auto-rickshaw`, `motorbike`, `car`, `bus`, `truck`. | Drop straight into Ultralytics YOLOv8 fine-tuning and merge with your Coimbatore frames. | **Yes — Best ROI** for getting auto-rickshaws into YOLOv8 quickly. |

### 2. Top-Down / Aerial / Elevated Views

| Dataset | Size | License | Format | How You Would Use It | Worth It for a Beginner? |
|---|---|---|---|---|---|
| **VisDrone-DET** | 10,209 static images (6,471 train / 548 val / 3,190 test); **~2–3 GB** compressed. | **CC BY-NC-SA 3.0** (non-commercial research). | Images + `.txt` boxes; natively supported in Ultralytics via `VisDrone.yaml`. | Pretraining YOLO for small vehicles seen from high/oblique drone angles (if your camera is high overhead/drone). | **Yes, if using drone/high-overhead camera**; skip if using street-level CCTV. |
| **UA-DETRAC** | 100 overpass/CCTV videos (>140,000 frames); **~5–6 GB** compressed. | **CC BY 4.0** / academic research. | JPEG frames + XML boxes (`car`, `bus`, `van`, `others`), convertible to YOLO. | Fine-tuning for elevated roadside CCTV angles (day/night/rain). No auto-rickshaws. | **Optional** — good for elevated CCTV, but large; subsample 1–2k frames if used. |
| **UAVDT** | 100 drone videos (~80,000 frames); ~4 GB archive (~13 GB unpacked). | Research / non-commercial (CC BY 4.0 variant depending on mirror). | JPEG sequences + `.txt` boxes (`car`, `truck`, `bus`). | Aerial vehicle detection/tracking pretraining. | **Skip** (VisDrone is easier and already integrated with Ultralytics). |
| **inD (RWTH Aachen)** / **CitySim** / **highD** | `inD`: 10h (4 German intersections); `CitySim`: 19h (12 sites); `highD`: 16.5h highways. | Free for **academic / non-commercial** research (registration required for `inD`/`highD`; GitHub terms for `CitySim`). | Trajectory CSVs, HD maps (OpenDRIVE/Lanelet2), rotated boxes (`CitySim`). Not standard YOLO image detection sets. | Extracting realistic vehicle trajectory/arrival profiles, *not* for training a Coimbatore YOLO detector. | **Skip for perception training.** |

### 3. ViT Scene-Context Labels

| Dataset | Size | License | Format | How You Would Use It | Worth It for a Beginner? |
|---|---|---|---|---|---|
| **BDD100K** | 100,000 keyframes (70k train / 10k val / 20k test); **~7+ GB** core images + JSON (1280×720 `.jpg`). | BSD 3-Clause / academic & research terms. | `.jpg` + JSON `attributes`: `weather` (`clear`, `overcast`, `rainy`, `foggy`, `snowy`), `timeofday` (`daytime`, `night`, `dawn/dusk`), `scene` (`city street`, `highway`, etc.). | Subsample ~2,000–4,000 images to train a lightweight **ViT weather/lighting classifier** (e.g., `daytime_clear`, `rainy`, `night`) so Grad-CAM highlights real weather/scene cues! | **Yes (subsampled)** — cleanest scene-context labels available. |
| **Traffic-Net** | 4,400 images (1,100 each: `sparse`, `dense`, `accident`, `fire`). | Web-scraped (custom/unspecified license on Kaggle — do not redistribute raw images). | Folders of `.jpg` images by class. | Quick experiment for a 4-class ViT congestion/incident head (`sparse` vs `dense`). | **Optional** — noisy web-scraped images; labeling your own congestion levels is cleaner. |
| **ACDC** / **DAWN** | `ACDC`: 5,509 images (1080p); `DAWN`: 1,000 images. | **CC BY-NC-SA 4.0** (non-commercial). | Images + segmentation (`ACDC`) / boxes (`DAWN`) across `fog`, `rain`, `snow`, `night`. | Stress-testing or supplementing adverse weather classes. | **Skip initially** (BDD100K already covers clear/rain/night/fog). |

> **Beginner Tip for ViT + Grad-CAM:** In your earlier `TrafficIQ/ai-core/xai/gradcam.py` (line 118), Grad-CAM backpropagates from `argmax(abs(cls_embedding))` on an *untrained* ViT head — which only explains generic ImageNet features, not traffic context. If you fine-tune a tiny **2- to 4-class linear classification head** on top of ViT (e.g. `Low / Medium / High Congestion` or `Clear / Rain / Night` using ~500–1,500 labeled frames from BDD100K + your footage), then Grad-CAM backpropagates from a real traffic-context logit and becomes genuinely meaningful!

### 4. Simple Workflow to Label Your Own Coimbatore Footage

You do **not** need to label 10,000 frames manually. Use a **semi-automated active-labeling loop**:
1. **Capture 3–5 short clips (60–90 seconds each)** from a steady elevated vantage point (footbridge, balcony, or upper-floor window overlooking a junction — different times of day if possible). Keep 1 clip completely untouched as your **held-out evaluation clip**.
2. **Extract keyframes** at 0.5–1 fps using OpenCV or FFmpeg (~150–300 frames total). Skip near-duplicate frames when traffic hasn't moved.
3. **Auto-pre-label with pretrained `yolov8s.pt`** (COCO classes `car`, `motorcycle`, `bus`, `truck`) writing YOLO `.txt` label files automatically.
4. **Correct & add `auto_rickshaw` in Roboflow (free tier) or local Label Studio / CVAT:**
   - Upload images + pre-labeled `.txt` files.
   - Because cars/bikes/buses/trucks are already boxed ~70–85% accurately, you spend most of your ~2–3 hours just fixing missed bikes and boxing **`auto_rickshaw`** (plus `ambulance` if any appear, or keep emergency override simulated/manual + optional detector).
5. **Train `yolov8s.pt` on Google Colab Free T4 GPU** (50–80 epochs, `imgsz=640`, mixing your ~250 Coimbatore frames with ~1,000–1,500 Roboflow Indian-traffic frames so the model doesn't overfit to one camera background). Export `best.pt` and run inference locally!

---

## E. Recommended Tech Stack (Windows-Compatible)

Verified against your machine's already-installed environment (`Python 3.13.15`, `Node v24.19.0`, `SUMO 1.28.0`):

| Layer | Recommended Stack | Target Versions (Windows) | Notes |
|---|---|---|---|
| **Perception** | `ultralytics`, `supervision`, `opencv-python`, `numpy` | `ultralytics>=8.3,<9` (`8.4.x` installed), `supervision>=0.25`, `opencv-python>=4.10` | Use `yolov8n.pt` or `yolov8s.pt` @ `640px` + `ByteTrack`. Train custom Indian weights on **Colab T4 GPU**; run inference locally on CPU (sampled FPS or pre-computed cache if needed for smooth UI). |
| **Explainability & Scene Context** | `torch`, `transformers`, `pillow` | `torch>=2.6` (`2.14.x` installed), `transformers>=5.0` (`5.18.0` installed) | Pretrained `google/vit-base-patch16-224` (or faster `WinKawaks/vit-tiny-patch16-224` on CPU) + small linear scene-context head + Grad-CAM hook. |
| **Simulation** | **Eclipse SUMO** + `traci` + `sumolib` | **SUMO `1.28.0`** (already installed at `C:\Program Files (x86)\SUMO\`) | Optionally add `gymnasium>=1.0`, `stable-baselines3>=2.4.0`, `sumo-rl` **only** if you reach the RL stretch goal (verified Python 3.13 compatible). |
| **Backend API & Streaming** | `fastapi`, `uvicorn[standard]`, `pydantic` | `fastapi>=0.115` (`0.142.2` installed), `pydantic>=2.10` (`2.12.5` installed), `uvicorn>=0.34` | Native FastAPI `WebSocket` streaming unified `TwinState + SignalDecision + Explanation + GradCAM` JSON at 2–5 Hz. |
| **Frontend Dashboard** | React + Vite + `lucide-react` + SVG Twin + lightweight charts (`recharts` or SVG) | **React 19 + Vite 6** (`node v24.19.0`, `npm 11.17.0` installed) | Matches your existing `TrafficIQ` frontend skills — no need to learn Streamlit. |

### Should You Use WSL?
**No — stay on native Windows 11/10.**
- **Why:** SUMO `1.28.0`, `netconvert`, `traci`, `sumolib`, Python `3.13.15`, Node `24.19.0`, FastAPI, PyTorch, Ultralytics, and Vite are **all already installed and working natively on your Windows machine**.
- Using WSL adds X11/WSLg headaches for `sumo-gui` and OpenCV calibration windows, plus file-system cross-boundary slowness between `D:\` and Linux.
- Only use **Google Colab** (in your browser) for GPU model training, since your local `torch` installation is CPU-only (`cuda: False`).

---

## F. Architecture & Folder Structure (Including TrafficIQ Reuse Map)

### 1. Proposed Modular Structure (`D:\mini projects\trafficiq`)

```text
trafficiq/
├── configs/
│   ├── intersection_roi.json       # Calibrated N/S/E/W + junction polygons
│   ├── controller_default.json     # Min/max green, yellow, all-red, weights
│   └── classes.yaml                # Vehicle classes (incl. auto_rickshaw)
├── data/                           # (gitignored) Raw/labeled clips & SUMO outputs
├── docs/
│   └── PLAN.md                     # This architecture & learning plan
├── perception/
│   ├── detector.py                 # YOLOv8 + ByteTrack wrapper (640px, CPU-friendly)
│   ├── approach_counter.py         # Polygon ROI assignment, queue/dwell & arrival rate/min
│   ├── calibrator.py               # Lightweight OpenCV 4-point ROI clicker (writes JSON)
│   └── demand_estimator.py         # Converts video counts -> hourly SUMO arrival rates
├── explainability/
│   ├── vit_context.py              # ViT scene embedding + optional linear head
│   ├── gradcam.py                  # ViT Grad-CAM heatmap overlay + base64 PNG encoder
│   └── decision_explainer.py       # Builds structured DecisionExplanation JSON + reason text
├── controllers/
│   ├── base.py                     # Policy interface & safety state machine (Y + All-Red)
│   ├── fixed_time.py               # Fixed-time baseline controller
│   ├── adaptive_rules.py           # Weighted demand + starvation guard + emergency override
│   ├── max_pressure.py             # Optional 2nd adaptive baseline (queue pressure)
│   └── rl_policy.py                # Optional stretch: SB3/sumo-rl policy wrapper
├── simulation/
│   ├── nets/
│   │   ├── intersection.nod.xml    # 4-way nodes
│   │   ├── intersection.edg.xml    # 2-lane arms
│   │   ├── intersection.tll.xml    # 2-phase (NS / EW + yellow + all-red) program
│   │   └── intersection.net.xml    # Compiled via netconvert
│   ├── demand_generator.py         # Generates deterministic .rou.xml per seed & rates
│   ├── sumo_runner.py              # TraCI loop: reads sensors -> runs policy -> sets phase
│   └── state_adapter.py            # Converts TraCI vehicles/lights -> TwinPayload JSON
├── evaluation/
│   ├── run_benchmark.py            # Runs Fixed vs Adaptive (vs Max-Pressure) on same seeds
│   ├── parse_sumo_metrics.py       # Parses tripinfo.xml / summary.xml / queue logs
│   └── plot_results.py             # Saves comparison bar/box plots & CSV tables
├── backend/
│   ├── main.py                     # FastAPI app + CORS + health + static/media endpoints
│   ├── routes/
│   │   ├── simulation.py           # Start/stop/seed SUMO run, choose controller policy
│   │   ├── video.py                # Upload video or run perception + arrival extraction
│   │   └── ws.py                   # Unified WebSocket streaming twin + explanation + Grad-CAM
│   └── schemas.py                  # Pydantic models (TwinPayload + ExplanationPayload)
├── frontend/
│   ├── package.json
│   └── src/
│       ├── pages/Dashboard.jsx     # Live Camera + SUMO Twin + Decision Explanation + Eval
│       └── components/
│           ├── IntersectionTwin.jsx    # Animated SVG driven by real SUMO coordinates
│           ├── ExplanationCard.jsx     # Inputs, phase scores, rule fired, reason string
│           ├── GradCamViewer.jsx       # Live/sampled Grad-CAM overlay & scene-context badge
│           └── BenchmarkCharts.jsx     # Fixed vs Adaptive wait/queue/throughput charts
└── tests/
    ├── test_signal_safety.py       # Verifies min/max green, yellow, all-red, starvation
    ├── test_demand_seeder.py       # Verifies identical .rou.xml across policies
    └── test_sumo_smoke.py          # Runs 60s headless SUMO smoke test
```

### 2. Exact Reuse Map from Your Own `D:\mini-project\TrafficIQ`

| Module in `D:\mini-project\TrafficIQ` | Action | Specific Details |
|---|---|---|
| `ai-core/vit/extract.py` (`extract_vit_features`) | **Reuse & adapt** | Reuse `AutoImageProcessor` + `AutoModel` loading and `last_hidden_state[:, 0, :]` CLS extraction; adapt to run per sampled frame in memory (not only offline `.npz` files). |
| `ai-core/fusion/fuse.py` (`YOLO_FEATURE_NAMES`, `fuse_features`) | **Reuse if needed** | Keep L2-normalized `[YOLO_features || ViT_CLS]` fusion pattern if you train a downstream congestion/scene classifier. |
| `ai-core/xai/gradcam.py` (`_resolve_target_layer`, `_gradcam_for_frame`) | **Reuse & upgrade** | Reuse the exact hook-based ViT Grad-CAM computation on `layernorm_before` of the last transformer block. **Upgrade:** replace `cls_embedding.abs().argmax()` (line 118) with your scene-context head's target logit so heatmaps reflect traffic scene semantics, and output base64 JPEG/PNG directly for WebSocket streaming. |
| `backend/controller/signal_controller.py` (`ApproachDemand`, `ControllerConfig`, `SignalState`, `SignalDecision`, `recommend_signal`) | **Reuse & clean up** | Your cleanest piece of code! Reuse the Pydantic schemas, demand-scoring structure, starvation guard (`_choose_phase` lines 294–318), and mandatory yellow/all-red clearance state machine. |
| `backend/controller/approach_observer.py` (`ApproachRegions`, `PolygonRegion`, `parse_approach_regions`) | **Reuse** | Reuse the Pydantic ROI schema and point-in-polygon logic for mapping YOLO detections to `north`/`south`/`east`/`west`/`junction`. |
| `backend/twin/models.py` & `mapping.py` (`TwinPayload`, `TwinVehicle`, `TwinDecision`) | **Reuse schema, replace source** | Reuse `TwinPayload` Pydantic schema (extend with `explanation` + `gradcam_image_b64` + `sim_metrics`). Instead of `TwinMapper` plotting video pixels directly onto the twin, populate `TwinVehicle` from **SUMO TraCI** coordinates! |
| `backend/api/websocket.py` & `frontend/src/components/{IntersectionTwin,GradCamPanel,AdaptiveSignalPanel}.jsx` | **Reuse as UI/WS templates** | Reuse the React SVG intersection geometry, smooth `requestAnimationFrame` interpolation (`IntersectionTwin.jsx` lines 29–49), and WebSocket subscriber pattern. |
| `backend/controller/simulation.py` (Bernoulli point queue) | **Replace** | Retire this toy queue loop in favor of `simulation/sumo_runner.py` + `evaluation/run_benchmark.py`. |

---

## G. Beginner Learning Path & Roadmap

### 1. What to Learn First (Before Writing Project Code)

1. **SUMO Basics (~3 hours):**
   - Official SUMO "Hello World" & "Quick Start" tutorials (`netconvert` from `.nod.xml` + `.edg.xml`, `.rou.xml` flows, running `sumo-gui` vs `sumo`).
   - How SUMO encodes traffic light states (`G`, `g`, `y`, `r`) in a phase string like `"GGrrGGrr"`.
2. **TraCI Basics (~2 hours):**
   - 6 functions cover 90% of what you need: `traci.start()`, `traci.simulationStep()`, `traci.lane.getLastStepVehicleNumber()`, `traci.lane.getLastStepHaltingNumber()`, `traci.vehicle.getPosition()`, `traci.trafficlight.setPhase()` / `setRedYellowGreenState()`.
3. **Optional RL Basics (~4 hours, *only* if attempting stretch goal):**
   - Gymnasium `reset()` / `step()` loop, Stable-Baselines3 `DQN` / `PPO`, and `sumo-rl`'s `SumoEnvironment(..., single_agent=True)`.

---

### 2. Ordered Milestones

| Milestone | Goal & Key Tasks | Clear "Done" Test | Rough Effort | Key Risks | What to Cut First if Short on Time |
|---|---|---|---|---|---|
| **M0: Setup & Hello-SUMO** | Initialize `D:\mini projects\trafficiq` git repo, venv, build 4-way XML network + `netconvert`, verify 60s `sumo-gui` run with cars stopping at red lights. | `pytest tests/test_sumo_smoke.py` passes and `sumo-gui` visually shows a 4-way cross with cars queuing and clearing cleanly. | **2–3 days** (6–10 hrs) | Wrong edge/connection directions in `netconvert` (cars colliding or missing turns). | Use `netedit` GUI instead of hand-writing `con.xml` if connections misbehave. |
| **M1: Signal Controllers & Safety Tests** | Implement `FixedTimeController` and `RuleBasedAdaptiveController` (min/max green, yellow, all-red, starvation guard) in `controllers/`. | Unit tests prove zero green-to-green jumps, clearance holds for exact `yellow + all_red` seconds, and starved side-street always gets served. | **2–3 days** (6–8 hrs) | Off-by-one step timing between TraCI `1s` steps and controller elapsed seconds. | Defer `MaxPressureController` and emergency override until M3 passes. |
| **M2: TraCI Closed-Loop Twin + Fixed-vs-Adaptive Benchmark** | Connect `controllers/` to SUMO via `traci` (`sumo_runner.py`), build `run_benchmark.py` running identical `.rou.xml` + seeds for Fixed vs Adaptive, log `tripinfo.xml` / `queue`. | Running `python -m evaluation.run_benchmark --seeds 42 43 44` outputs a table + PNG chart showing wait time, queue length, and throughput for both policies. | **4–5 days** (10–15 hrs) | Adaptive performing worse than Fixed-Time due to poor min/max green or overly frequent switching. | Tune on 3 scenarios (balanced, peak, asymmetric); skip multi-hour sweeps initially. |
| **M3: Perception & Video-to-SUMO Seeder** | Build `perception/` with `yolov8n/s + ByteTrack`, 4-approach ROI counter, and `demand_estimator.py`. Optionally fine-tune YOLO on Coimbatore + Indian vehicle data on Colab. | Given an intersection video + ROI JSON, script outputs per-approach arrival rates (`veh/hr`), class mix, and generates a matching `.rou.xml` that runs in M2. | **5–7 days** (12–18 hrs) | Camera angle occlusion causing missed detections or noisy arrival rates. | Use stock `yolov8s.pt` first to prove the end-to-end pipeline; swap in custom Coimbatore-tuned weights once labeling is done. |
| **M4: ViT Scene Context + Grad-CAM + Explanation Object** | Reuse/upgrade TrafficIQ's `vit` + `gradcam.py`; build `decision_explainer.py` producing `{inputs, phase_scores, computed_green_s, reason, gradcam_b64}`. | For any sampled frame + SUMO step, backend produces a valid JSON explanation + visually sensible Grad-CAM overlay image. | **3–4 days** (8–12 hrs) | Running ViT Grad-CAM every frame on CPU is too slow (~200–500 ms/frame). | Run Grad-CAM **only on decision boundaries** (every 3–5s or on phase switch), never on every frame! |
| **M5: FastAPI WebSocket + React Dashboard** | Build `backend/` WS endpoint streaming live video detections + SUMO twin vehicles/lights + explanation card + Grad-CAM + benchmark charts to React. | Browser shows live animated SUMO 4-way twin reacting to signals alongside camera perception, live reason string, Grad-CAM heatmap, and Fixed-vs-Adaptive chart. | **5–6 days** (12–16 hrs) | Video YOLO + SUMO + WebSocket stuttering on CPU during live demo. | Pre-process the video once into cached per-frame perception JSON + annotated frames, and stream synchronized with live SUMO TraCI! |
| **M6: Polish, Emergency Override & Tests** | Add emergency-vehicle manual/detector trigger (with mandatory clearance!), clean README (crediting `akhil-codec/TrafficSENSE`), end-to-end tests. | All tests pass; full 2-minute demo script runs reliably from one command. | **2–3 days** (6–8 hrs) | Emergency override interrupting mid-yellow safely. | Keep emergency override as a clean UI/simulated trigger rather than training a separate emergency detector. |
| **M7 (Optional Stretch): RL Controller (`sumo-rl` + SB3)** | Wrap 4-way SUMO net in `sumo-rl` (`DQN` or `PPO`), train headless, add to `run_benchmark.py` alongside Fixed & Rule-Based. | Trained RL policy beats Fixed-Time on >= 3 unseen evaluation seeds and logs action + state-attribution reason string. | **7–12 days** (20+ hrs) | Slow CPU training; reward hacking/starvation; Python 3.13 checkpoint mismatch if trained on Colab. | **First thing to cut** if behind schedule — Rule-Based + Max-Pressure + SUMO + Grad-CAM is already a complete, strong project. |

**Total Core Plan (M0–M6):** ~3.5 to 4.5 weeks of steady part-time student work (~60–85 hours).

---

## H. Decisions Needed From You Before Coding Starts

1. **Your Coimbatore Footage & Camera Angle:** Do you already have recorded 4-way intersection clips from Coimbatore, or do you still need to shoot them? What angle will they be (footbridge/balcony oblique view, drone top-down, or street-level)? *(Determines whether VisDrone/UA-DETRAC pretraining helps and how we draw the 4 ROIs.)*
2. **Compute Environment:** Confirmed your current Python environment has CPU-only PyTorch (`cuda: False`). Do you have an NVIDIA GPU on your laptop (just missing CUDA drivers), or is your machine CPU-only and you will rely on **Google Colab** for training?
3. **Intersection Phase Complexity:** Are you happy starting with a **2-phase signal** (`North/South` together, `East/West` together, like `TrafficIQ`), or do you want a **4-phase signal** (one arm at a time, like `TrafficSENSE`'s `IntersectionSignalController`)? *(2-phase is standard for symmetric 4-way intersections and gives much lower wait times; 4-phase matches Indian intersections with heavy unchannelized right turns.)*
4. **Emergency Vehicle Scope:** Should emergency priority be a **dashboard button / simulated SUMO emergency vehicle** first, or do you want an actual emergency-vehicle detection class in your custom YOLO model?
5. **ViT Scene-Context Target:** Do you want to keep ViT frozen + Grad-CAM (like `TrafficIQ` M8) OR spend ~1 extra day fine-tuning a small **2–4 class scene-context head** (e.g., `Low / Medium / High Congestion` or `Clear / Rain / Night` on BDD100K + your frames) so Grad-CAM highlights truly task-relevant traffic evidence?
6. **Live Demo Mode:** During live dashboard demos, do you prefer **live on-the-fly YOLO + SUMO** (slower FPS on CPU, e.g., 2–5 FPS) or **pre-analyzed video perception playback synced in real time with a live SUMO TraCI simulation** (smooth 15–30 FPS)?
