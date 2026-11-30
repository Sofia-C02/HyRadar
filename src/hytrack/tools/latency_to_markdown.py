from argparse import ArgumentParser
from pathlib import Path

import pandas as pd

LATENCY_CSV_FILENAME = 'latency_sequence_summary.csv'
COLUMN_NAMES = {
    'sequence_id': 'Sequence',
    'n_frames': 'Frames',
    'mean_latency_ms': 'Mean (ms)',
    'p95_latency_ms': 'P95 (ms)',
}
SELECT_COLUMNS = ['Sequence', 'Frames', 'Mean (ms)', 'P95 (ms)']


def to_markdown(tracker_dir: str):
    """Convert latency results to a markdown table ready to be copied.

    Args:
        tracker_dir (str): Path to the directory containing the latency results.
    """
    latency_csv = Path(tracker_dir) / LATENCY_CSV_FILENAME

    df = pd.read_csv(latency_csv)
    df = df.rename(columns=COLUMN_NAMES)
    df = df[SELECT_COLUMNS]

    print(df.to_markdown(index=False, floatfmt='.2f'))


if __name__ == '__main__':
    parser = ArgumentParser(prog='Converts latency results into a markdown table.')
    parser.add_argument(
        'tracker_dir', type=str, help='Path to the evaluation directory of the tracker.'
    )

    args = parser.parse_args()

    to_markdown(args.tracker_dir)
