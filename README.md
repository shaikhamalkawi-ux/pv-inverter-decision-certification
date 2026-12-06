# PV inverter decision certification

Research companion to **Mathematical Decision Certification for PV Inverter Monitoring with Incomplete Telemetry** (Solar Energy author-review manuscript).

- [Interactive HTML application](https://shaikhamalkawi-ux.github.io/pv-inverter-decision-certification/) — PV Decision Lab v2.0: guided snapshot certificates, fleet overview, alert budgets, offline retrieval frontier, receiver checks and evidence.
- [Engineering examples](https://shaikhamalkawi-ux.github.io/pv-inverter-decision-certification/engineering.html) — direct entry to the integrated alert-screening module.
- [Extended mathematical and engineering notes](technical/EXTENDED_METHODS.md).
- [Reproducibility guide](reproducibility/README.md) — 60 exact archived code extracts, independent portable checks and aggregate verification.
- [Aggregate evidence](results/README.md) and [source identity/attribution](data/README.md).

The web examples use HTML, CSS and JavaScript only; Python is for scientific verification. Inputs stay in the browser. This is a selected public research companion, not a complete raw-data release, formal software license, or plant controller. It does not diagnose physical faults, prove prospective site-wide benefits, or guarantee field network deadlines. The controlled full research archive preserves the remaining scripts, private input records and pre-condensation exposition. No restricted SUPSI/HKUST rows, private manuscript files, credentials or third-party raw datasets are released here. Author/source-rights clearance and permanent repository DOI remain separate from public visibility.


## Electronic supplementary material

The shortened supplementary PDF retains the core evidence. The [electronic table appendix](technical/SUPPLEMENTARY_TABLES.md) (also as a [formatted PDF](technical/SUPPLEMENTARY_TABLES.pdf)) contains eleven secondary tables and the original temporal-sensitivity figure S3. [Extended supplementary notes](technical/EXTENDED_SUPPLEMENTARY_NOTES.md) retain selected original methods and sensitivity details. Original IDs, values and denominators are preserved. No raw measurement release is implied.

## PV Decision Lab v2.0

The updated HTML companion uses exact fixed-point arithmetic for admitted decimal inputs, includes a guided same-snapshot example, graphical bounds, per-inverter results, finite ambiguity witnesses, per-outage alert timelines and offline event frontier, matched-attempt read allocation, detailed same-run receiver checks, and local CSV/JSON exports. See [verification and limits](technical/WEB_APP_V2.md) and run `python3 reproducibility/check_web_app.py` (Python + Node.js) to reproduce the independent 9,052-case check of the JavaScript calculation core. The earlier scientific appendix commit remains unchanged. No new empirical result is asserted.

## HET-1 synthetic engineering explorer

[Open the engineering evidence explorer](https://shaikhamalkawi-ux.github.io/pv-inverter-decision-certification/simulation.html). The prospective heterogeneous-feeder test covers six fleet sizes, 576 converged AC snapshots and 37,632 snapshot-mask cases. See [technical results and limits](technical/HET1_ENGINEERING.md), [frozen design](simulation/HET1_DESIGN.md), [solver source](simulation/heterogeneity.py) and the [original complete synthetic result archive](results/het1/HET1_run.zip). This is an independent synthetic extension, not field validation or a live scheduling policy. It leaves the original manuscript evidence and fixed appendix commit intact.
