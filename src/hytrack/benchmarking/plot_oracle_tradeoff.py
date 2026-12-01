import argparse
import configparser
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from hytrack.config import OUTPUTS_DIR


def get_window_frame_counts(sequences: pd.Series, dataset_dir: Path) -> np.ndarray:
    counts = []
    for seq_win in sequences:
        ini_path = dataset_dir / seq_win / 'seqinfo.ini'
        if not ini_path.is_file():
            raise FileNotFoundError(f'Missing seqinfo.ini: {ini_path}')
        parser = configparser.ConfigParser()
        parser.read(ini_path)
        counts.append(int(parser['Sequence']['seqLength']))
    return np.array(counts, dtype=float)


def compute_oracle_curve(
    kf_csv: Path,
    radarmotr_csv: Path,
    deltas_csv: Path,
    dataset_dir: Path,
) -> pd.DataFrame:
    df_kf = pd.read_csv(kf_csv)
    df_radarmotr = pd.read_csv(radarmotr_csv)
    df_deltas = pd.read_csv(deltas_csv)

    df_kf = df_kf[df_kf['Sequence'] != 'COMBINED'].copy()
    df_radarmotr = df_radarmotr[df_radarmotr['Sequence'] != 'COMBINED'].copy()

    df = (
        df_kf[['Sequence', 'HOTA', 'mean_latency_ms']]
        .merge(
            df_radarmotr[['Sequence', 'HOTA', 'mean_latency_ms']],
            on='Sequence',
            suffixes=('_kf', '_radarmotr'),
        )
        .merge(df_deltas[['Sequence', 'delta_HOTA']], on='Sequence')
    )

    weights = get_window_frame_counts(df['Sequence'], dataset_dir=dataset_dir)

    thresholds = [-np.inf, -10.0, -5.0, 0.0, 2.0, 5.0, 10.0, 20.0, np.inf]
    records = []

    for tau in thresholds:
        use_radarmotr = df['delta_HOTA'] >= tau
        hota = np.where(use_radarmotr, df['HOTA_radarmotr'], df['HOTA_kf'])
        latency = np.where(
            use_radarmotr, df['mean_latency_ms_radarmotr'], df['mean_latency_ms_kf']
        )

        weighted_hota = np.average(hota, weights=weights)
        weighted_latency = np.average(latency, weights=weights)
        radarmotr_pct = 100.0 * use_radarmotr.mean()

        records.append(
            {
                'threshold_delta_HOTA': tau,
                'radarmotr_usage_pct': round(radarmotr_pct, 1),
                'weighted_HOTA': round(weighted_hota, 2),
                'avg_latency_ms': round(weighted_latency, 2),
            }
        )

    return pd.DataFrame(records)


def plot_oracle_curve(curve_df: pd.DataFrame, output_png: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)

    pareto_df = curve_df[curve_df['threshold_delta_HOTA'] >= 0.0]
    dominated_df = curve_df[curve_df['threshold_delta_HOTA'] <= 0.0]

    ax.plot(
        pareto_df['avg_latency_ms'],
        pareto_df['weighted_HOTA'],
        marker='o',
        linewidth=2,
        color='#0072B2',
        label='Oracle Pareto Frontier (τ ≥ 0)',
    )
    ax.plot(
        dominated_df['avg_latency_ms'],
        dominated_df['weighted_HOTA'],
        marker='o',
        linestyle='--',
        linewidth=1.5,
        color='#0072B2',
        alpha=0.65,
        label='Suboptimal Region (τ < 0)',
    )

    kf_only = curve_df.iloc[-1]
    radarmotr_only = curve_df.iloc[0]

    kf_label = (
        f'KF Only ({kf_only["weighted_HOTA"]:.1f} HOTA, '
        f'{kf_only["avg_latency_ms"]:.1f} ms)'
    )
    radarmotr_label = (
        f'RadarMOTR Only ({radarmotr_only["weighted_HOTA"]:.1f} HOTA, '
        f'{radarmotr_only["avg_latency_ms"]:.1f} ms)'
    )

    ax.scatter(
        [kf_only['avg_latency_ms']],
        [kf_only['weighted_HOTA']],
        color='#009E73',
        marker='v',
        s=95,
        edgecolor='black',
        linewidth=0.6,
        zorder=5,
        label=kf_label,
    )
    ax.scatter(
        [radarmotr_only['avg_latency_ms']],
        [radarmotr_only['weighted_HOTA']],
        color='#D55E00',
        marker='X',
        s=95,
        edgecolor='black',
        linewidth=0.6,
        zorder=5,
        label=radarmotr_label,
    )

    label_offsets = {
        0.0: (10, 0),
        2.0: (-38, 14),
        5.0: (-105, 5),
        10.0: (8, -10),
        20.0: (8, -10),
    }
    for _, row in curve_df.iterrows():
        tau = row['threshold_delta_HOTA']
        if tau in label_offsets:
            ax.annotate(
                f'τ={tau:g} ({row["radarmotr_usage_pct"]:.0f}% RadarMOTR)',
                (row['avg_latency_ms'], row['weighted_HOTA']),
                textcoords='offset points',
                xytext=label_offsets[tau],
                fontsize=8.5,
            )

    max_lat = curve_df['avg_latency_ms'].max()
    min_hota = curve_df['weighted_HOTA'].min()
    max_hota = curve_df['weighted_HOTA'].max()

    ax.set_xlim(0, max_lat * 1.1)
    ax.set_ylim(min_hota - 1.5, max_hota + 1.5)
    ax.set_title('Oracle Accuracy vs. Average Latency Tradeoff', fontsize=12)
    ax.set_xlabel('Frame-Weighted Average Latency (ms / frame)', fontsize=10)
    ax.set_ylabel('Frame-Weighted Window HOTA (%)', fontsize=10)
    ax.grid(True, linestyle='--', alpha=0.5)
    ax.legend(loc='lower right', fontsize=8.5)
    fig.tight_layout()
    fig.savefig(output_png)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Compute and plot the Oracle HOTA vs. Latency tradeoff curve.'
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
        '--deltas',
        type=Path,
        required=True,
        help='Path to deltas CSV',
    )
    parser.add_argument(
        '--dataset-dir',
        type=Path,
        required=True,
        help='Path to windowed dataset directory (to read seqinfo.ini frame counts)',
    )
    parser.add_argument(
        '-n',
        '--name',
        type=str,
        required=True,
        help='Output filename prefix inside outputs/ (without extension)',
    )
    args = parser.parse_args()

    curve_df = compute_oracle_curve(
        args.kf, args.radarmotr, args.deltas, dataset_dir=args.dataset_dir
    )

    csv_out = OUTPUTS_DIR / f'{args.name}_curve.csv'
    png_out = OUTPUTS_DIR / f'{args.name}_tradeoff.png'

    curve_df.to_csv(csv_out, index=False)
    plot_oracle_curve(curve_df, png_out)


if __name__ == '__main__':
    main()
