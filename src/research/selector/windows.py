from RadarMOTR.datasets.radartrack import RadarSequence
from research.selector.features import extract_frame_features

def extract_window_features(sequence: RadarSequence, window_size: int) -> list[dict]:
    # Discard incomplete windows
    total_frames = len(sequence) - (len(sequence) % window_size)
    windows = []

    # Windows
    for start_idx in range(0, total_frames, window_size):
        window_features = []
        # Frames per window
        for frame_idx in range(start_idx, start_idx + window_size):
            image, targets = sequence[frame_idx]
            proposals = targets['proposals']

            features = extract_frame_features(image, proposals)
            window_features.append(features)
        
        windows.append(window_features)

    return windows