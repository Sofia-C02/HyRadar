import csv
import json
import time
from collections.abc import Callable
from statistics import mean
from typing import TypeVar

import numpy as np
import torch

T = TypeVar('T')


class LatencyMeter:
    """Collect and summarize latency measurements."""

    def __init__(self):
        self.latencies_ms: list[float] = []

    @staticmethod
    def _synchronize() -> None:
        if torch.cuda.is_available():
            torch.cuda.synchronize()

    def start(self) -> None:
        self._synchronize()
        self.start_time = time.perf_counter()

    def stop(self) -> None:
        self._synchronize()
        elapsed_ms = (time.perf_counter() - self.start_time) * 1000

        self.latencies_ms.append(elapsed_ms)

    def measure(self, function: Callable[..., T], *args) -> T:
        self.start()
        try:
            return function(*args)
        finally:
            self.stop()

    @staticmethod
    def _summarize(latencies_ms: list[float]) -> dict[str, float]:
        return {
            'n_frames': len(latencies_ms),
            'mean_latency_ms': mean(latencies_ms),
            'p95_latency_ms': np.percentile(latencies_ms, 95),
        }

    def summary(self) -> dict[str, float]:
        if not self.latencies_ms:
            raise ValueError('No latency measurements available.')

        return self._summarize(self.latencies_ms)


class SequenceLatencyMeter(LatencyMeter):
    """Collect per-frame latency measurements grouped by sequence."""

    def __init__(self):
        super().__init__()
        self.records = {}
        self.sequence_id = None

    def set_sequence(self, sequence_id: str):
        self.sequence_id = sequence_id
        self.records[sequence_id] = []

    def measure(self, function, *args) -> T:
        frame_idx = args[0]

        result = super().measure(function, *args)

        self.records[self.sequence_id].append(
            {
                'frame_idx': frame_idx,
                'latency_ms': self.latencies_ms[-1],
            }
        )

        return result

    def sequence_summaries(self) -> dict:
        summaries = {}
        for sequence_id, records in self.records.items():
            latencies_ms = [record['latency_ms'] for record in records]

            if not latencies_ms:
                continue
            summaries[sequence_id] = self._summarize(latencies_ms)

        return summaries

    def save_summary_csv(self, filepath: str) -> None:
        """Save per-sequence and combined latency summaries to CSV."""
        rows = [
            {
                'sequence_id': sequence_id,
                **summary,
            }
            for sequence_id, summary in self.sequence_summaries().items()
        ]
        rows.append({
            'sequence_id': 'COMBINED',
            **self.summary(),
        })
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    'sequence_id',
                    'n_frames',
                    'mean_latency_ms',
                    'p95_latency_ms',
                ],
            )
            writer.writeheader()
            writer.writerows(rows)

    def save_records_json(self, filepath: str) -> None:
        """Save per-frame latency measurements grouped by sequence."""
        with open(filepath, 'w') as f:
            json.dump(self.records, f, indent=2)