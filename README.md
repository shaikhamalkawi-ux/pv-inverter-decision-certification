# Mathematical decision certification for PV inverter monitoring

This public repository currently contains a self-contained, synthetic **Path B** demonstrator for the manuscript *Mathematical Decision Certification for PV Inverter Monitoring with Incomplete Telemetry*. It is an author-review companion, not the complete scientific release.

## Use the application

- Open `index.html` in a browser (no server, Python runtime, or external dependency required).
- On GitHub Pages, use the `main` branch and `/ (root)` folder as the publishing source.
- Try the three example buttons. They reproduce the mathematical five-member witness: target 0.5, initially observed peer 0.5, three unknown peers; reveal two valid same-clock readings of 1.

The initial median interval is [0, +infinity], after one reply [0.25, +infinity], and after two replies [0.75, 1]. Only the last step certifies active-low. A failed reply adds no information.

## Mathematical scope

The target must be measured and finite nonnegative. Unknown peer readings independently range over finite nonnegative values with no upper rating cap. The upper endpoint may be infinite. The median uses the arithmetic mean of the middle two ranks when the number of peers is even. With normalized activity floor 0.1 and ratio 0.95, the class is inactive below the activity floor, active-not-low at or above the ratio boundary, and active-low strictly below it. A decision is certified exactly when the two endpoint classes agree. The interactive implementation uses exact fixed-point integer comparisons for accepted decimal input, with a six-fractional-digit interface limit. Its zero and infinity endpoints are mathematical bounds, not imputed readings.

## Reproducibility

Run `python3 reproducibility/certificate_demo.py` to execute the independent exact-rational reference and synthetic example tests. Python is used for verification only; the interface is HTML/CSS/JavaScript.

## Release boundaries

No third-party raw data, confidential manuscript archive, restricted source evidence, or site-specific measurement values are included. The research team's full replay and archived code/data release require the documented author and redistribution-rights checks. No repository DOI or general code license is asserted before approval. This demo does not implement the full screening, allocation, protected-slot, FIFO, or TCP experiment pipeline. It does not diagnose physical faults, control a plant, or guarantee field network delivery.
