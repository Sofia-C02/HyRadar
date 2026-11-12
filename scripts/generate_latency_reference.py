
import csv
import importlib.util
import json
import os
import sys
from functools import wraps
from typing import Any

from research.benchmarking import LatencyMeterRecords
from research.config import RADARMOTR_DIR, SELECTOR_RESULTS_DIR

CSV_PATH = SELECTOR_RESULTS_DIR / 'latency_ref.csv'
SUMMARY_PATH = SELECTOR_RESULTS_DIR / 'latency_ref_summary.json'
EVAL_PATH = RADARMOTR_DIR / 'eval.py'


def main():
    SELECTOR_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Switch to RadarMOTR directory
    original_cwd = os.getcwd()
    sys.path.insert(0, str(RADARMOTR_DIR))
    os.chdir(RADARMOTR_DIR)

    try:
        # Import eval.py
        spec = importlib.util.spec_from_file_location(
            'radarmotr_eval',
            EVAL_PATH,
        )
        eval_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(eval_module)

        # Replace LatencyMeter with this subclass
        eval_module.LatencyMeter = LatencyMeterRecords

        # Capture the latency meter and set the sequence ID
        captured_meter = None
        orig_track = eval_module.Tracker.track
        @wraps(orig_track)
        def track_with_sequence(
            self,
            loader: Any,
            seq_id: str,
            output_dir: str,
            latency_meter=None
        ) -> Any:
            nonlocal captured_meter

            if latency_meter is not None:
                captured_meter = latency_meter
                latency_meter.set_sequence(seq_id)

            return orig_track(
                self, loader, seq_id, output_dir, latency_meter
            )

        eval_module.Tracker.track = track_with_sequence

        # Run RadarMOTR on the training split without augmentation.
        run = eval_module.ex.run(
            named_configs=[
                'radarmotr',
                'latency'
            ],
            config_updates={
                'split': 'train',
                'augment_data': False,
            },
        )

        if run.status != 'COMPLETED':
            raise RuntimeError(f'RadarMOTR evaluation failed: {run.status}')

        # Save per-frame latency measurements
        latency_meter = captured_meter
        with open(CSV_PATH, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['sequence_id', 'frame_idx', 'latency_ms'])

            for sequence_id, records in latency_meter.records.items():
                for record in records:
                    writer.writerow([
                        sequence_id,
                        record['frame_idx'],
                        record['latency_ms'],
                    ])

        # Save latency summary
        summary = latency_meter.summary()

        with open(SUMMARY_PATH, 'w') as f:
            json.dump(summary, f, indent=4)

        print(f'Latency measurements saved to {CSV_PATH}')
        print(f'Latency summary saved to {SUMMARY_PATH}')

    finally:
        os.chdir(original_cwd)
        sys.path.remove(str(RADARMOTR_DIR))


if __name__ == '__main__':
    main()
