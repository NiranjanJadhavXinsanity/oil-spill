"""
spill_detection/preprocessing/augmentation.py
=============================================
Lightweight augmentation helpers for training the U-Net on SAR-like images.

Only what a student team actually needs is included:
  * random flips (horizontal / vertical)
  * random rotations (90° steps, as SAR speckle has no meaningful orientation)
  * mild additive gaussian noise

Each function returns a NEW array; the originals are never mutated.
"""

import numpy as np


def random_flip(image, mask):
    """Randomly flip an image+mask pair ('lr' / 'ud' or unchanged)."""
    axis = np.random.choice([None, 1, 0])
    if axis is None:
        return image, mask
    return np.flip(image, axis=axis).copy(), np.flip(mask, axis=axis).copy()


def random_rotate90(image, mask):
    """Randomly rotate both arrays by a multiple of 90 degrees."""
    k = np.random.randint(0, 4)
    if k == 0:
        return image, mask
    return np.rot90(image, k).copy(), np.rot90(mask, k).copy()


def add_gaussian_noise(image, sigma=0.02):
    """Add mild gaussian noise (simulates SAR speckle)."""
    noise = np.random.normal(0, sigma, size=image.shape)
    return np.clip(image + noise, 0, 1).astype(image.dtype)


def augment_pair(image, mask):
    """Apply the full augmentation set to one training pair."""
    image, mask = random_flip(image, mask)
    image, mask = random_rotate90(image, mask)
    image = add_gaussian_noise(image)
    return image, mask