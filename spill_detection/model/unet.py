"""
spill_detection/model/unet.py
=============================
Minimal, readable U-Net (Ronneberger et al., 2015) for single-channel SAR
segmentation of oil spills.

PyTorch is imported lazily. If PyTorch is not installed the module still loads
and `UNet` is `None` — the pipeline simply falls back to demo mode.

Train with:      python -m spill_detection.model.train
Predict with:    python -m spill_detection.model.predict --image <path>
"""

try:
    import torch
    import torch.nn as nn

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    nn = None
    torch = None


def build_unet():
    """Return a fresh UNet instance or None when PyTorch is missing."""
    if not TORCH_AVAILABLE:
        return None
    return UNet(in_channels=1, out_channels=1)


if TORCH_AVAILABLE:

    class DoubleConv(nn.Module):
        """Two 3x3 convs + ReLU + BN (the classic U-Net block)."""

        def __init__(self, in_ch, out_ch):
            super().__init__()
            self.conv = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
            )

        def forward(self, x):
            return self.conv(x)

    class UNet(nn.Module):
        """Compact U-Net: down path, bottleneck, up path, output conv."""

        def __init__(self, in_channels=1, out_channels=1, features=(32, 64, 128, 256)):
            super().__init__()
            self.downs = nn.ModuleList()
            self.pools = nn.ModuleList()
            prev = in_channels
            for f in features:
                self.downs.append(DoubleConv(prev, f))
                self.pools.append(nn.MaxPool2d(2))
                prev = f

            self.bottleneck = DoubleConv(features[-1], features[-1] * 2)

            self.ups = nn.ModuleList()
            self.up_convs = nn.ModuleList()
            for f in reversed(features):
                self.up_convs.append(
                    nn.ConvTranspose2d(f * 2, f, 2, stride=2)
                )
                self.ups.append(DoubleConv(f * 2, f))

            self.out_conv = nn.Conv2d(features[0], out_channels, 1)

        def forward(self, x):
            skip = []
            for down, pool in zip(self.downs, self.pools):
                x = down(x)
                skip.append(x)
                x = pool(x)

            x = self.bottleneck(x)

            for i in range(len(self.ups)):
                x = self.up_convs[i](x)
                s = skip[len(skip) - 1 - i]
                # pad if needed so skip/up shapes match
                if x.shape != s.shape:
                    diff_y = s.shape[2] - x.shape[2]
                    diff_x = s.shape[3] - x.shape[3]
                    x = nn.functional.pad(x, [diff_x // 2, diff_x - diff_x // 2,
                                              diff_y // 2, diff_y - diff_y // 2])
                x = torch.cat([x, s], dim=1)
                x = self.ups[i](x)

            return self.out_conv(x)

else:

    class UNet:  # type: ignore
        """Placeholder used when PyTorch is not installed."""

        def __init__(self, *args, **kwargs):
            raise RuntimeError(
                "PyTorch is not installed. Run: pip install torch torchvision"
            )