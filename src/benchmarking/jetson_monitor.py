import time
import threading
from statistics import mean
from typing import Callable, TypeVar

T = TypeVar('T')


# https://github.com/rbonghi/jetson_stats/blob/master/jtop/jtop.py
class JetsonMonitor:
    '''Collect system-wide memory and power consumption measurements.'''

    def __init__(self, interval: float = 1.0):
        self.interval = interval
        self.samples: list[dict] = []
        self.thread = None
        self.stop_event = threading.Event()

    def start(self) -> None:
        self.samples.clear()
        self.stop_event.clear()

        self.thread = threading.Thread(
            target=self._monitor,
            daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join()
        self.thread = None

    def measure(self, function: Callable[..., T], *args) -> T:
        self.start()
        try:
            return function(*args)
        finally:
            self.stop()

    def _monitor(self) -> None:
        from jtop import jtop
        
        with jtop() as jetson:
            while not self.stop_event.is_set() and jetson.ok():
                # RAM measurements in KB
                ram = jetson.memory['RAM']
                ram_used_mb = ram['used'] / 1024.0

                # Power measurements in mW
                power_data = jetson.power
                total_power_w = power_data['tot']['power'] / 1000.0

                # Individual power rails
                # Note: VDD_IN contains the same information as the total power above
                rails = {}
                for name, rail in power_data['rail'].items():
                    rail_total_power = rail['power']
                    
                    rails[name] = {
                        "total_power_w": rail_total_power / 1000.0,
                    }

                self.samples.append({
                    'timestamp': time.perf_counter(),
                    'ram_used_mb': ram_used_mb,
                    'total_power_w': total_power_w,
                    'rails': rails,
                })
                self.stop_event.wait(self.interval)

    # E = P * t
    def calculate_total_energy(self) -> float:
        total_energy = 0.0
        if len(self.samples) < 2:
            return total_energy
        
        for i in range(len(self.samples) - 1):
            s1 = self.samples[i]
            s2 = self.samples[i + 1]

            delta_t = s2['timestamp'] - s1['timestamp']

            avg_power = (s1['total_power_w'] + s2['total_power_w']) / 2.0

            total_energy += avg_power * delta_t

        return total_energy

    def summary(self, n_frames) -> dict:
        if not self.samples:
            raise ValueError('No Jetson measurements available.')

        ram_values = [sample['ram_used_mb'] for sample in self.samples]

        power_values = [sample['total_power_w'] for sample in self.samples]

        energy_j = self.calculate_total_energy()

        rails_data = {}
        for sample in self.samples:
            for name, rail in sample['rails'].items():
                if name not in rails_data:
                    rails_data[name] = []
                rails_data[name].append(rail['total_power_w'])

        mean_rails_power = {}
        for name, rail_total_power in rails_data.items():
            mean_rails_power[name] = {
                'mean_power_w': mean(rail_total_power)
            }

        return {
            'n_samples': len(self.samples),
            'mean_ram_mb': mean(ram_values),
            'peak_ram_mb': max(ram_values),
            'mean_power_w': mean(power_values),
            'peak_power_w': max(power_values),
            'rails': mean_rails_power,
            'energy_j': energy_j,
            'energy_per_frame_j': energy_j / n_frames
        }