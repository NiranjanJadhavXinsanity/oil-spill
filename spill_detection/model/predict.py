"""
spill_detection/model/predict.py
================================
Run a trained U-Net on a SAR image and return the segmentation mask.

The model weight file is expected at:
    spill_detection/models/unet_spill.pt

If the file (or PyTorch) is missing, `run_inference` returns
`(None, False)` so the caller knows to fall back to demo mode.
"""

import os

import numpy as np

MODELS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "models",
)
WEIGHT_PATH = os.path.join(MODELS_DIR, "unet_spill.pt")


def model_available() -> bool:
    """True when we can actually run the neural network."""
    return os.path.exists(WEIGHT_PATH)


def load_model():
    """Load the trained U-Net. Raises FileNotFoundError when absent."""
    from .unet import build_unet, TORCH_AVAILABLE

    if not TORCH_AVAILABLE:
        raise RuntimeError("PyTorch not installed (pip install torch torchvision).")
    if not os.path.exists(WEIGHT_PATH):
        raise FileNotFoundError(f"No weights at {WEIGHT_PATH}.")

    import torch

    model = build_unet()
    state = torch.load(WEIGHT_PATH, map_location="cpu")
    model.load_state_dict(state)
    model.eval()
    return model


def run_inference(image: np.ndarray):
    """Segment `image` (2D float32 [0,1]).

    Returns:
        (mask, True)   when inference succeeded
        (None, False)  when the model/weights are unavailable
    """
    if not model_available():
        return None, False

    try:
        from .unet import TORCH_AVAILABLE
        import torch
        from ..preprocessing.preprocess import to_model_input

        if not TORCH_AVAILABLE:
            return None, False

        model = load_model()
        with torch.no_grad():
            x = torch.from_numpy(to_model_input(image))
            logits = model(x)
            prob = torch.sigmoid(logits)
            mask = (prob > 0.5).squeeze().cpu().numpy().astype(bool)
        return mask, True
    except Exception:
        # Model exists but failed to run -> treat as unavailable
        return None, False