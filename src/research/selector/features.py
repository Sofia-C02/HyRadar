import numpy as np
import torch

def extract_frame_features(image: torch.Tensor, proposals: torch.Tensor) -> dict:
    img_height, img_width = image.shape[-2:]
    proposals = proposals.detach().cpu().numpy()
    detection_count = len(proposals)

    if detection_count == 0:
        return {
            'detection_count': 0,
            
            'mean_confidence': 0.0,
            'std_confidence': 0.0,
            
            'mean_box_area': 0.0,
            'std_box_area': 0.0,
            
            'mean_center_horizontal': 0.0,
            'std_center_horizontal': 0.0,
            
            'mean_center_vertical': 0.0,
            'std_center_vertical': 0.0,
            
            'mean_center_position': 0.0,
            'std_center_position': 0.0,
        }

    # MOT detection format
    left = proposals[:, 0]
    top = proposals[:, 1]
    box_width = proposals[:, 2]
    box_height = proposals[:, 3]
    confidence = proposals[:, 4]

    # Confidence
    mean_confidence = np.mean(confidence)
    std_confidence = np.std(confidence)

    # Bounding-box area
    box_area = (box_width * box_height) / (img_width * img_height)
    mean_box_area = np.mean(box_area)
    std_box_area = np.std(box_area)

    # Bounding-box centers
    center_horizontal = (left + box_width / 2) / img_width
    center_vertical = (top + box_height / 2) / img_height

    mean_center_horizontal = np.mean(center_horizontal)
    std_center_horizontal = np.std(center_horizontal)

    mean_center_vertical = np.mean(center_vertical)
    std_center_vertical = np.std(center_vertical)

    mean_center_position = np.sqrt(
        mean_center_horizontal**2 + mean_center_vertical**2
    )
    std_center_position = np.sqrt(
        std_center_horizontal**2 + std_center_vertical**2
    )

    return {
        'detection_count': detection_count,
        
        'mean_confidence': float(mean_confidence),
        'std_confidence': float(std_confidence),
        
        'mean_box_area': float(mean_box_area),
        'std_box_area': float(std_box_area),
        
        'mean_center_horizontal': float(mean_center_horizontal),
        'std_center_horizontal': float(std_center_horizontal),
        
        'mean_center_vertical': float(mean_center_vertical),
        'std_center_vertical': float(std_center_vertical),
        
        'mean_center_position': float(mean_center_position),
        'std_center_position': float(std_center_position),
    }