import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from hyradar.config import OUTPUTS_DIR


def md_to_csv(md_path: Path, csv_path: Path) -> Path:
    rows = []

    with md_path.open('r', encoding='utf-8') as f:
        for line in f:
            stripped_line = line.strip()
            if not stripped_line.startswith('|') or ':' in stripped_line:
                continue

            values = [value.strip() for value in stripped_line.split('|')[1:-1]]
            rows.append(values)

    if not rows:
        raise ValueError(f'No valid Markdown table rows found in {md_path}')

    with csv_path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerows(rows)

    return csv_path


def json_to_csv(json_path: Path, csv_path: Path) -> Path:
    with json_path.open('r', encoding='utf-8') as f:
        latency_data = json.load(f)

    rows = []
    for seq_name, seq_data in latency_data['sequences'].items():
        for window in seq_data['windows']:
            rows.append(
                {
                    'Sequence': f'{seq_name}_w{window["window_id"]:04d}',
                    'mean_latency_ms': window['mean_latency_ms'],
                    'p95_latency_ms': window['p95_latency_ms'],
                    'total_latency_ms': window['total_latency_ms'],
                }
            )

    if not rows:
        raise ValueError(f'No window entries found in {json_path}')

    with csv_path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    return csv_path


def join_csv_columns(
    tracking_file: Path,
    latency_file: Path,
    output_csv_path: Path,
) -> Path:
    df_tracking = pd.read_csv(tracking_file)
    df_latency = pd.read_csv(latency_file)

    merged_df = pd.merge(df_tracking, df_latency, on='Sequence', how='outer')
    merged_df.to_csv(output_csv_path, index=False)

    return output_csv_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            'Convert tracking (.md) and latency (.json) windowed metrics to '
            '.csv files and join them by window columns.'
        )
    )
    parser.add_argument('tracking_file', type=Path, help='Path to tracking .md table')
    parser.add_argument('latency_file', type=Path, help='Path to latency .json file')
    parser.add_argument(
        '-n',
        '--name',
        type=str,
        required=True,
        help='Output filename prefix inside RadarMOTR-Research/outputs without .csv',
    )
    args = parser.parse_args()

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    run_prefix = args.name.removesuffix('_merged')
    final_output_path = OUTPUTS_DIR / f'{args.name}_merged.csv'
    tracking_csv = OUTPUTS_DIR / f'{run_prefix}_tracking.csv'
    latency_csv = OUTPUTS_DIR / f'{run_prefix}_latency.csv'

    md_to_csv(args.tracking_file, tracking_csv)
    json_to_csv(args.latency_file, latency_csv)
    join_csv_columns(tracking_csv, latency_csv, final_output_path)


if __name__ == '__main__':
    main()
