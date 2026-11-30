# spill_detection/ — Oil spill detection module

Satellite (Sentinel-1 SAR) image → preprocess → U-Net segmentation →
spill polygon, area, centroid, confidence.

## Two clearly separated modes

### 1. Demo / heuristic mode (default — runs everywhere)
`inference/detect_spill.py` marks every result `source = "demo"` or
`"heuristic"`. It uses a transparent "dark patch" threshold on a generated
sample SAR image — oil shows up dark in SAR. This is **not** real AI output
and is labelled as such in the API and UI.

### 2. Real U-Net mode (optional)
Drop trained PyTorch weights at `spill_detection/models/unet_spill.pt` and
the same pipeline returns `source = "model"` results.

## Files

| Path | Purpose |
|------|---------|
| `model/unet.py` | Readable U-Net (Encoder → bottleneck → decoder → 1x1 conv) |
| `model/predict.py` | Load weights + run inference (`mask`, or `None` if unavailable) |
| `model/train.py` | Training script (`python -m spill_detection.model.train`) |
| `preprocessing/preprocess.py` | Load/grayscale/resize/normalise images |
| `preprocessing/augmentation.py` | Flips, 90° rotations, gaussian noise (SAR speckle) |
| `inference/detect_spill.py` | Public entry point: `detect_demo()` / `detect_from_uploaded_image()` |
| `utils/mask_to_polygon.py` | Binary mask → connected component → geo polygon |
| `utils/area_calculator.py` | Shoelace area on an equirectangular grid → km² |
| `models/` | Where trained weights go (git-ignored) |

## Using the real model

```bash
pip install torch torchvision
# put image/_mask.png training pairs under data/satellite/processed,
# then run:
python -m spill_detection.model.train --data data/satellite/processed --epochs 40
```

When `unet_spill.pt` appears, image uploads automatically switch to real
inference (`source: "model"`), verified on `/api/health` via
`unet_available`.