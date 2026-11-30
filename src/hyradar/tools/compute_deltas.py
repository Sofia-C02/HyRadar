import argparse
from pathlib import Path

import pandas as pd

from hyradar.config import OUTPUTS_DIR


def compute_tracker_deltas(
    kf_csv: Path,
    radarmotr_csv: Path,
    output_csv: Path,
) -> Path:
    df_kf = pd.read_csv(kf_csv)
    df_radarmotr = pd.read_csv(radarmotr_csv)

    df_kf = df_kf[df_kf['Sequence'] != 'COMBINED'].copy()
    df_radarmotr = df_radarmotr[df_radarmotr['Sequence'] != 'COMBINED'].copy()
    merged = pd.merge(
        df_kf, df_radarmotr, on='Sequence', suffixes=('_kf', '_radarmotr')
    )

    deltas = pd.DataFrame({'Sequence': merged['Sequence']})
    for metric in ('HOTA', 'DetA', 'AssA', 'mean_latency_ms'):
        deltas[f'delta_{metric}'] = (
            merged[f'{metric}_radarmotr'] - merged[f'{metric}_kf']
        ).round(2)
    deltas.to_csv(output_csv, index=False)

    return output_csv


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            'Compute per-window metric and latency deltas between RadarMOTR and KF.'
        )
    )
    parser.add_argument(
        '--kf',
        type=Path,
        required=True,
        help='Path to KF merged CSV',
    )
    parser.add_argument(
        '--radarmotr',
        type=Path,
        required=True,
        help='Path to RadarMOTR merged CSV',
    )
    parser.add_argument(
        '-n',
        '--name',
        type=str,
        required=True,
        help='Output filename prefix inside HyRadar/outputs without .csv',
    )
    args = parser.parse_args()

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUTS_DIR / f'{args.name}.csv'
    compute_tracker_deltas(args.kf, args.radarmotr, out_path)


if __name__ == '__main__':
    main()
