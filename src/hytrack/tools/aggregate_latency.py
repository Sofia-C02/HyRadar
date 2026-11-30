import argparse
from pathlib import Path

import pandas as pd

from hytrack.config import OUTPUTS_DIR
from hytrack.tools.merge_metrics import join_csv_columns


def aggregate_latency_csvs(csv_paths: list[Path], output_csv: Path) -> Path:
    df_latencies = [pd.read_csv(path) for path in csv_paths]
    combined = pd.concat(df_latencies, ignore_index=True)

    aggregated = combined.groupby('Sequence', as_index=False, sort=False)[
        ['mean_latency_ms', 'p95_latency_ms', 'total_latency_ms']
    ].median()

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    aggregated.to_csv(output_csv, index=False)
    return output_csv


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            'Aggregate multiple *_latency.csv runs into a single per-window '
            'median CSV and join with a tracking CSV.'
        )
    )
    parser.add_argument(
        'inputs',
        nargs='+',
        type=Path,
        help='Paths to *_latency.csv files from multiple runs',
    )
    parser.add_argument(
        '--tracking',
        type=Path,
        required=True,
        help='Path to *_tracking.csv to join into <name>_merged.csv',
    )
    parser.add_argument(
        '-n',
        '--name',
        type=str,
        required=True,
        help='Output filename prefix inside HyTrack/outputs without .csv',
    )
    args = parser.parse_args()

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    latency_csv = OUTPUTS_DIR / f'{args.name}_latency.csv'
    merged_csv = OUTPUTS_DIR / f'{args.name}_merged.csv'

    aggregate_latency_csvs(args.inputs, latency_csv)
    join_csv_columns(args.tracking, latency_csv, merged_csv)


if __name__ == '__main__':
    main()
