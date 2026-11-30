# Research notes

Short, student-friendly pointers for the SIH submission. Add your own
references and findings here as the project develops.

## Oil spills and SAR

* Oil slicks dampen the short waves that backscatter radar energy, so they
  appear as **dark regions** in Sentinel‑1 SAR imagery.
* Sentinel‑1 (C‑band) provides all‑weather, day/night coverage — ideal for
  marine monitoring.
* Challenges: look‑alikes (wind shadow, biogenic films, rain cells), speckle
  noise, coastal land boundaries.
* Classic approaches: thresholding, segmentation (edge-based / U-net style
  CNNs), followed by morphological cleanup.

Suggested starting point: ESA Sentinel‑1 user guides and the "Sentinel‑1
SAR oil spill detection" tutorial datasets.

## AIS analysis

* AIS is a VHF reporting system (position, course, speed, heading, MMSI).
  Historical archives (e.g., regional databases) power retro‑investigations.
* Analysis steps used here: cleaning → spatial filtering → temporal filtering
  → trajectory reconstruction → behaviour features.
* Behavioural signals of interest: sudden speed changes, sharp course
  changes, stopping near a slick, AIS gaps, deviation from shipping lanes.

## Correlation logic

* No single source proves responsibility. Combining spatial proximity,
  temporal overlap, trajectory similarity and behavioural anomaly gives
  ranked *candidates* for further investigation and boarding inspection.
* This mirrors how marine regulators short‑list suspect vessels before
  evidence gathering.

## Important limitations (state in your submission)

* Prototype correlation weights are design values, not validated models.
* AIS gaps and coverage holes reduce confidence.
* SAR look‑alikes can cause false positives without ground truth.