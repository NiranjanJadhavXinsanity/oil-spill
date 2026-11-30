"""
scripts/generate_sample_data.py
===============================
One-time generator for the demo sample datasets:

  * data/satellite/sample/sample_sar.png  - synthetic SAR-like scene with a
                                            dark oil-patch signature
  * data/ais/sample/sample_ais.csv        - synthetic AIS records for 4
                                            vessels near the demo spill

This is SYNTHETIC DATA for demonstrating the SIH prototype workflow. The
backend also auto-generates these files on first use, so this script is
optional — run it if you want the files to exist before starting the demo.

Usage:
  python scripts/generate_sample_data.py
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from spill_detection.inference.detect_spill import generate_sample_image  # noqa: E402
from vessel_tracking.data_processing.sample_ais import ensure_sample_ais_csv  # noqa: E402


def main():
    print("Generating SeaSpill Sentinel sample data...")

    image_path = generate_sample_image()
    print(f"[+] Satellite sample image:  {image_path}")

    ais_path = ensure_sample_ais_csv()
    print(f"[+] AIS sample dataset:      {ais_path}")

    print("Done.")


if __name__ == "__main__":
    main()