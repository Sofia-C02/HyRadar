import argparse
import configparser
import csv
import shutil
from copy import deepcopy
from pathlib import Path
from typing import TypedDict


# Sequence Metadata I/O
# ---------------------
class SequenceInfo(TypedDict):
    length: int
    config: configparser.ConfigParser


def read_sequence_info(sequence_dir: Path) -> SequenceInfo:
    seqinfo_path = sequence_dir / 'seqinfo.ini'
    if not seqinfo_path.exists():
        raise FileNotFoundError(seqinfo_path)

    config = configparser.ConfigParser()
    config.read(seqinfo_path)
    if not config.has_section('Sequence'):
        raise ValueError(f'Missing [Sequence] section in {seqinfo_path}')

    return {
        'length': config.getint('Sequence', 'seqLength'),
        'config': config,
    }


def write_sequence_info(
    seqinfo_path: Path,
    sequence_name: str,
    n_frames: int,
    sequence_info: SequenceInfo,
) -> None:
    config = deepcopy(sequence_info['config'])

    config.set('Sequence', 'name', sequence_name)
    config.set('Sequence', 'seqLength', str(n_frames))

    seqinfo_path.parent.mkdir(parents=True, exist_ok=True)
    with seqinfo_path.open('w') as f:
        config.write(f)


# Sequence Map I/O
# ---------------------
def read_sequence_ids(sequence_map_path: Path) -> list[str]:
    with sequence_map_path.open() as f:
        sequence_ids = [
            line.strip()
            for line in f
            if line.strip() and line.strip().lower() != 'name'
        ]
    return sequence_ids


def write_sequence_map(
    sequence_map_path: Path,
    sequence_names: list[str],
) -> None:
    sequence_map_path.parent.mkdir(parents=True, exist_ok=True)
    with sequence_map_path.open('w') as f:
        f.write('name\n')
        for sequence_name in sequence_names:
            f.write(f'{sequence_name}\n')


# Frame Window Slicing
# ----------------------
def generate_window_rows(
    source_file_path: Path,
    destination_file_path: Path,
    start_frame: int,
    end_frame: int,
) -> int:
    if not source_file_path.exists():
        raise FileNotFoundError(source_file_path)
    destination_file_path.parent.mkdir(parents=True, exist_ok=True)

    rows_written = 0
    with (
        source_file_path.open(newline='') as src,
        destination_file_path.open('w', newline='') as dest,
    ):
        reader = csv.reader(src)
        writer = csv.writer(dest)

        for row in reader:
            if not row:
                continue

            original_frame = int(row[0])
            if start_frame <= original_frame <= end_frame:
                row[0] = str(original_frame - start_frame + 1)
                writer.writerow(row)
                rows_written += 1

    return rows_written


# Dataset Generation
# ------------------
def build_windowed_dataset(
    source_dataset_dir: Path,
    sequence_map_path: Path,
    tracker_prediction_dirs: dict[str, Path],
    dest_dataset_dir: Path,
    tracker_output_dir: Path,
    window_size: int,
) -> tuple[list[str], list[str], list[str], int, list[str]]:
    sequence_ids = read_sequence_ids(sequence_map_path)
    if not sequence_ids:
        raise ValueError(f'No sequences found in {sequence_map_path}')

    if dest_dataset_dir.exists():
        shutil.rmtree(dest_dataset_dir)

    tracker_names = list(tracker_prediction_dirs)
    for tracker_name in tracker_names:
        tracker_window_dir = tracker_output_dir / f'{tracker_name}_w{window_size}'
        if tracker_window_dir.exists():
            shutil.rmtree(tracker_window_dir)

    all_windows = []
    complete_windows = []
    total_partial = 0
    for sequence_id in sequence_ids:
        source_sequence_dir = source_dataset_dir / sequence_id

        sequence_info = read_sequence_info(source_sequence_dir)
        sequence_length = sequence_info['length']

        gt_file_path = source_sequence_dir / 'gt' / 'gt.txt'
        if not gt_file_path.exists():
            raise FileNotFoundError(gt_file_path)

        for _, prediction_dir in tracker_prediction_dirs.items():
            pred_file_path = prediction_dir / f'{sequence_id}.txt'
            if not pred_file_path.exists():
                raise FileNotFoundError(pred_file_path)

        for window_id, start_frame in enumerate(
            range(1, sequence_length + 1, window_size),
            start=1,
        ):
            end_frame = min(start_frame + window_size - 1, sequence_length)
            n_frames = end_frame - start_frame + 1

            window_name = f'{sequence_id}_w{window_id:04d}'
            all_windows.append(window_name)

            if n_frames == window_size:
                complete_windows.append(window_name)
            else:
                total_partial += 1

            sequence_dir = dest_dataset_dir / window_name
            write_sequence_info(
                seqinfo_path=sequence_dir / 'seqinfo.ini',
                sequence_name=window_name,
                n_frames=n_frames,
                sequence_info=sequence_info,
            )
            generate_window_rows(
                source_file_path=gt_file_path,
                destination_file_path=sequence_dir / 'gt' / 'gt.txt',
                start_frame=start_frame,
                end_frame=end_frame,
            )

            for tracker_name, prediction_dir in tracker_prediction_dirs.items():
                pred_file_path = prediction_dir / f'{sequence_id}.txt'

                pred_destination_path = (
                    tracker_output_dir
                    / f'{tracker_name}_w{window_size}'
                    / f'{window_name}.txt'
                )
                generate_window_rows(
                    source_file_path=pred_file_path,
                    destination_file_path=pred_destination_path,
                    start_frame=start_frame,
                    end_frame=end_frame,
                )
    seqmap_dir = dest_dataset_dir / 'seqmaps'
    write_sequence_map(
        sequence_map_path=seqmap_dir / 'all.txt',
        sequence_names=all_windows,
    )
    write_sequence_map(
        sequence_map_path=seqmap_dir / 'complete.txt',
        sequence_names=complete_windows,
    )
    return (
        sequence_ids,
        all_windows,
        complete_windows,
        total_partial,
        tracker_names,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Generate windowed RDTrack dataset and tracker predictions.'
    )
    parser.add_argument(
        '--source-dataset',
        type=Path,
        required=True,
        help='Original split directory, e.g. data/dataset/RDTrack/rdtrack-val.',
    )
    parser.add_argument(
        '--sequence-map',
        type=Path,
        required=True,
        help=(
            'Original sequence map, e.g. data/dataset/RDTrack/seqmaps/rdtrack-val.txt.'
        ),
    )
    parser.add_argument(
        '--kf-predictions',
        type=Path,
        required=True,
        help='Directory containing KF files named <sequence_id>.txt.',
    )
    parser.add_argument(
        '--radarmotr-predictions',
        type=Path,
        required=True,
        help='Directory containing RadarMOTR files named <sequence_id>.txt.',
    )
    parser.add_argument(
        '--destination-dataset',
        type=Path,
        required=True,
        help='Output directory for new windowed dataset.',
    )
    parser.add_argument(
        '--tracker-output',
        type=Path,
        required=True,
        help='Output directory for windowed tracker prediction files.',
    )
    parser.add_argument(
        '--window-size',
        type=int,
        default=20,
        help='Number of frames per window (default: 20).',
    )
    args = parser.parse_args()
    if args.window_size < 1:
        parser.error('--window-size must be at least 1.')

    source_dataset_dir = args.source_dataset.resolve()
    sequence_map_path = args.sequence_map.resolve()

    tracker_prediction_dirs = {
        'kf': args.kf_predictions.resolve(),
        'radarmotr': args.radarmotr_predictions.resolve(),
    }

    dest_dataset_dir = args.destination_dataset.resolve()
    tracker_output_dir = args.tracker_output.resolve()

    if not source_dataset_dir.is_dir():
        raise NotADirectoryError(source_dataset_dir)

    if not sequence_map_path.is_file():
        raise FileNotFoundError(sequence_map_path)

    (sequence_ids, all_windows, complete_windows, partial_count, tracker_names) = (
        build_windowed_dataset(
            source_dataset_dir=source_dataset_dir,
            sequence_map_path=sequence_map_path,
            tracker_prediction_dirs=tracker_prediction_dirs,
            dest_dataset_dir=dest_dataset_dir,
            tracker_output_dir=tracker_output_dir,
            window_size=args.window_size,
        )
    )

    print('\nWindowed dataset generation complete.')
    print(f'Original sequences: {len(sequence_ids)}')
    print(f'Total windows generated: {len(all_windows)}')
    print(f'Complete windows: {len(complete_windows)}')
    print(f'Incomplete final windows: {partial_count}')
    print(f'Window size: {args.window_size}')
    print(f'Destination dataset: {dest_dataset_dir}')
    print(f'Tracker predictions: {tracker_output_dir}')
    print(f'Trackers: {", ".join(tracker_names)}')
    print(f'All-window sequence map: {dest_dataset_dir / "seqmaps" / "all.txt"}')
    print(
        f'Complete-window sequence map: {dest_dataset_dir / "seqmaps" / "complete.txt"}'
    )


if __name__ == '__main__':
    main()
