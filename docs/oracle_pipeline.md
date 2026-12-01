# Oracle Selector

## Automated Pipeline
Run from `HyTrack/` to execute Steps 1–6 end-to-end:

```bash
# Full run (Steps 1–6)
./scripts/run_oracle_pipeline.sh -w 20

# Reuse existing Step 1 baselines and median-aggregate latency across 5 timed runs
./scripts/run_oracle_pipeline.sh -w 20 -r 5 --skip-baselines

# Sweep multiple window sizes on the validation split and plot combined ablation curve
./scripts/run_oracle_pipeline.sh -w 5 -r 3
for w in 10 20 30; do
  ./scripts/run_oracle_pipeline.sh -w "\$w" -r 3 --skip-baselines
done

# Final Oracle evaluation on the held-out test split (once ideal window size is chosen)
./scripts/run_oracle_pipeline.sh -w <ideal_w> -s test -r 3
```

* `-w, --window-size`: Fixed window length in frames (required).
* `-s, --split`: Dataset split (default: `val`).
* `-r, --runs`: Number of timed latency runs to median-aggregate (default: `1`; runs 1 discarded warmup pass when `> 1`).
* `--skip-baselines`: Skip Step 1 if baseline predictions already exist.

> **Note on Output Naming:** When using `run_oracle_pipeline.sh`, all generated files in `HyTrack/outputs/` are automatically prefixed with `<split>_` (e.g., `val_w20_oracle_curve.csv`, `val_w20_oracle_tradeoff.png`, `train_w20_deltas.csv`, `test_w20_oracle_tradeoff.png`).

---

## 1. Generate Baseline Predictions
Run from `RadarMOTR/` to generate the full-sequence baseline predictions required for windowing:

```bash
# Kalman Filter baseline
python eval.py with kf split=val tracker_dirname=kf_baseline

# RadarMOTR ResNet-18 baseline
python eval.py with radarmotr resnet18 split=val tracker_dirname=radarmotr_baseline
```

**Outputs created (inside `RadarMOTR/`):**
* **Kalman Filter Baseline Predictions:** `data/trackers/rdtrack-val/kf_baseline`
* **RadarMOTR Baseline Predictions:** `data/trackers/rdtrack-val/radarmotr_baseline`

---

## 2. Build Windowed Dataset & Prediction Directories
Run from `RadarMOTR/` to split the validation ground truth and baseline tracker predictions into fixed-length windows (e.g., `window_size=20`):

```bash
python -m hytrack.tools.build_windowed_dataset \
  --source-dataset data/dataset/RDTrack/rdtrack-val \
  --sequence-map data/dataset/RDTrack/seqmaps/rdtrack-val.txt \
  --kf-predictions data/trackers/rdtrack-val/kf_baseline \
  --radarmotr-predictions data/trackers/rdtrack-val/radarmotr_baseline \
  --destination-dataset data/dataset/RDTrack/windowed-rdtrack-val \
  --tracker-output data/trackers/rdtrack-val \
  --window-size 20
```

**Outputs created (inside `RadarMOTR/`):**
* **Windowed Ground Truth & Sequence Map:** `data/dataset/RDTrack/windowed-rdtrack-val` (and `data/dataset/RDTrack/seqmaps/windowed-rdtrack-val.txt`)
* **Windowed Kalman Filter Predictions:** `data/trackers/rdtrack-val/kf_w{window_size}` (e.g., `kf_w20`)
* **Windowed RadarMOTR Predictions:** `data/trackers/rdtrack-val/radarmotr_w{window_size}` (e.g., `radarmotr_w20`)

---

## 3. Run Windowed Evaluation & Extract Tracking Metrics (`.md`)
Run from `RadarMOTR/` to evaluate each tracker:

> **Important:** Both `tracker_dirname` and the `.md` output directory (`data/trackers/rdtrack-val/<tracker_dirname>/`) must match the exact `kf_w{window_size}` and `radarmotr_w{window_size}` folders generated in Step 2 (for example, `kf_w20` and `radarmotr_w20` when `window_size=20`).

```bash
# Kalman Filter windowed evaluation (window_size=20)
python eval.py with kf latency split=val window_size=20 tracker_dirname=kf_w20 | awk '/^\| Sequence.*HOTA/,/^\| COMBINED/' > data/trackers/rdtrack-val/kf_w20/kf_w20_metrics.md

# RadarMOTR ResNet-18 windowed evaluation (window_size=20)
python eval.py with radarmotr resnet18 latency split=val window_size=20 tracker_dirname=radarmotr_w20 | awk '/^\| Sequence.*HOTA/,/^\| COMBINED/' > data/trackers/rdtrack-val/radarmotr_w20/radarmotr_w20_metrics.md
```

**Outputs created (inside `RadarMOTR/`):**
* **Windowed Tracking Metrics (`.md`):**
  - `data/trackers/rdtrack-val/kf_w{window_size}/kf_w{window_size}_metrics.md`
  - `data/trackers/rdtrack-val/radarmotr_w{window_size}/radarmotr_w{window_size}_metrics.md`
* **Windowed Latency Metrics:**
  - `data/trackers/rdtrack-val/kf_w{window_size}/latency_window_summary.json` (or `latency_window_summary_run{i}.json` across multiple runs)
  - `data/trackers/rdtrack-val/radarmotr_w{window_size}/latency_window_summary.json` (or `latency_window_summary_run{i}.json` across multiple runs)

---

## 4. Convert & Merge Windowed Metrics into `.csv`
Run from `RadarMOTR/` to convert the `.md` tracking table and `.json` latency metrics into `.csv` files and join them on `Sequence` (pass the run prefix to `-n`, e.g., `val_kf_w20` or `val_kf_w20_run1`):

```bash
# Kalman Filter merged metrics (window_size=20)
python -m hytrack.tools.merge_metrics \
  data/trackers/rdtrack-val/kf_w20/kf_w20_metrics.md \
  data/trackers/rdtrack-val/kf_w20/latency_window_summary.json \
  -n val_kf_w20

# RadarMOTR ResNet-18 merged metrics (window_size=20)
python -m hytrack.tools.merge_metrics \
  data/trackers/rdtrack-val/radarmotr_w20/radarmotr_w20_metrics.md \
  data/trackers/rdtrack-val/radarmotr_w20/latency_window_summary.json \
  -n val_radarmotr_w20
```

*(Optional)* If aggregating multiple timed runs (`_run1`, `_run2`, ...) manually:

```bash
python -m hytrack.tools.aggregate_latency \
  ../outputs/val_kf_w20_run*_latency.csv \
  --tracking ../outputs/val_kf_w20_run1_tracking.csv \
  -n val_kf_w20
```

**Outputs created (inside `HyTrack/outputs/`):**
* **Intermediate CSVs:**
  - `<split>_kf_w{window_size}_tracking.csv` (or `<split>_kf_w{window_size}_run{i}_tracking.csv`)
  - `<split>_kf_w{window_size}_latency.csv` (or `<split>_kf_w{window_size}_run{i}_latency.csv`)
  - `<split>_radarmotr_w{window_size}_tracking.csv` (or `<split>_radarmotr_w{window_size}_run{i}_tracking.csv`)
  - `<split>_radarmotr_w{window_size}_latency.csv` (or `<split>_radarmotr_w{window_size}_run{i}_latency.csv`)
* **Merged CSVs:**
  - `<split>_kf_w{window_size}_merged.csv` (or `<split>_kf_w{window_size}_run{i}_merged.csv`)
  - `<split>_radarmotr_w{window_size}_merged.csv` (or `<split>_radarmotr_w{window_size}_run{i}_merged.csv`)

---

## 5. Compute Per-Window Metric & Latency Deltas
Run from `HyTrack/` to subtract the Kalman Filter baseline scores from RadarMOTR on each window (`RadarMOTR - KF`):

```bash
python -m hytrack.tools.compute_deltas \
  --kf outputs/val_kf_w20_merged.csv \
  --radarmotr outputs/val_radarmotr_w20_merged.csv \
  -n val_w20_deltas
```

**Outputs created (inside `HyTrack/outputs/`):**
* **Deltas CSV:** `<split>_w{window_size}_deltas.csv` (contains `Sequence`, `delta_HOTA`, `delta_DetA`, `delta_AssA`, and `delta_mean_latency_ms`)

---

## 6. Run Oracle Threshold Sweep & Tradeoff Curve
Run from `HyTrack/` to sweep `delta_HOTA` thresholds and plot the accuracy–latency upper bound:

```bash
python -m hytrack.benchmarking.oracle_tradeoff \
  --kf outputs/val_kf_w20_merged.csv \
  --radarmotr outputs/val_radarmotr_w20_merged.csv \
  --deltas outputs/val_w20_deltas.csv \
  --dataset-dir RadarMOTR/data/dataset/RDTrack/windowed-rdtrack-val \
  -n val_w20_oracle
```

**Outputs created (inside `HyTrack/outputs/`):**
* **Oracle Sweep Table:** `<split>_w{window_size}_oracle_curve.csv`
* **Accuracy–Latency Tradeoff Plot:** `<split>_w{window_size}_oracle_tradeoff.png`

---

## 7. Plot Multi-Window Ablation Curve
Run from `HyTrack/` after sweeping multiple window sizes (Step 6) to overlay all Oracle Pareto curves onto a single comparison figure:

```bash
python -m hytrack.tools.plot_window_ablation \
  -w 5 10 20 30 \
  -s val \
  -n val_window_ablation
```

**Outputs created (inside `HyTrack/outputs/`):**
* **Combined Window Ablation Plot:** `<split>_window_ablation.png`
