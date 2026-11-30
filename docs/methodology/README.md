# Methodology

## Objective

> Evidence-based candidate-vessel identification for oil spills using
> satellite imagery correlated with AIS vessel data.

## Method (as implemented)

1. **Detection** — locating the dark SAR signature, segmenting it, computing
   a geo polygon, centroid, area (km²) and a confidence estimate.
   - Demo: transparent "dark patch" heuristic, clearly labelled.
   - Real: U-Net segmentation once model weights are available.
2. **Time windowing** — the spill detection timestamp is expanded to an
   estimated start/end window to bound the AIS search.
3. **AIS filtering** — records are kept within a 15 km investigation radius
   and the (padded) time window.
4. **Trajectory reconstruction** — ordered position series per vessel.
5. **Behaviour anomalies** — Isolation Forest over speed/course/gaps/turning
   features.
6. **Correlation** — weighted combination of four independent evidences
   (distance, time, trajectory, behaviour).
7. **Reporting** — human-readable report describing candidates and calling
   for further investigation.

## Deliverable wording

The system always describes the output as:

* "Candidate vessel for further investigation"
* "Potential source vessel"
* "High correlation with available evidence"

It **never** states "Vessel X caused the oil spill."

## Evaluation rubric for the SIH judges

- [ ] Demo runs on a fresh machine with **no** database required
- [ ] Demo and real modes are visually and structurally separated
- [ ] Correlation output stays scientific (candidate, not culprit)
- [ ] Sample satellite + AIS data ship with the project
- [ ] One-click "Run Demo Investigation" workflow
- [ ] Clear READMEs, modular code, `.env` for secrets