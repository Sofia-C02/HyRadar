import time
import torch
import numpy as np
from statistics import mean
from typing import Callable, TypeVar

T = TypeVar('T')


class LatencyMeter:
    '''Collect per-frame tracking latency measurements.'''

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

    def summary(self) -> dict[str, float]:
        if not self.latencies_ms:
            raise ValueError('No latency measurements available.')

        return {
            'n_frames': len(self.latencies_ms),
            'mean_latency_ms': mean(self.latencies_ms),
            'p95_latency_ms': np.percentile(self.latencies_ms, 95),
        }


class LatencyMeterRecords(LatencyMeter):
    '''Collect per-frame latency measurements grouped by sequence.'''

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

        self.records[self.sequence_id].append({
            'frame_idx': frame_idx,
            'latency_ms': self.latencies_ms[-1],
        })

        return result