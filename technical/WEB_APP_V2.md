# PV Decision Lab v2.0 — public application verification

This is an interface-only extension of the existing research companion. It does not change the CR1-SE2-L2 manuscript, empirical evidence, thresholds or scientific conclusions. The scientific appendix remains pinned at `fa97de0d9b89964af8d36b40da06763bce85c78f`.

## Modules

1. Snapshot certificate (Path B): exact integer endpoint classes, feasible classes, finite ambiguity witnesses, guided same-snapshot readback, per-inverter leave-one-out fleet results, read history and CSV/JSON export. The plot is schematic; decisions use exact arithmetic. Input limit: 2–65 members, six decimal places; unknown completion values remain unbounded finite nonnegative values, independent of the interface limit. No missing observation is imputed. The finite witness selects H greater than twice the decision/activity boundaries and no smaller than every observed peer, including the even-median case.
2. Bounded alert screening (Path A): reference-preserving positive-only guard, exposure cap, before/after timeline, optional known-truth accounting and single-outage offline event frontier. Unknown truth is not treated as negative. Contiguous event metrics require complete truth; they are retrospective, not operational performance predictions.
3. Read allocation and delivery (Path C): offline fixed-reply ordering at matched attempt budgets (initially measured targets only); exact receiver identity/time/state check, inclusive or strict deadline, detailed failure reasons and exports. No full protected-slot or FIFO implementation, field-network guarantee or live scheduler is claimed.
4. Frozen research evidence: selected manuscript results and links to pinned appendix, extended methods, code and source provenance. Synthetic calculations and archived aggregate evidence are kept distinct.

HTML/CSS/JavaScript operate locally in the browser; Python remains the independent scientific verification layer. No analytics, API keys or telemetry upload. Old `engineering.html` links redirect to the integrated alert module. A reader can choose the read-and-delivery module in the navigation bar.

## Verification

Run `python3 reproducibility/check_web_app.py` from the repository (Python 3.10+, Node.js, no third-party dependencies). The independent Fraction-based oracle tests the actual JavaScript engine:

- 3,880 snapshot cases, including exact boundaries, missing targets, even/odd medians, feasible class sets and finite witnesses.
- 1,600 bounded guard cases with independent literal scan, invariants and brute-force offline event subset oracle.
- 500 read-frontier cases with independent subset enumeration at every budget.
- 3,072 receiver cases for identity, time and retained state.
- Total 9,052/9,052 synthetic cases PASS. No new field validation is implied.

Local Chromium tests: 31/31 checks PASS (isolated document with exact source assets, desktop and mobile layout, guided example, CSV/JSON exports, boundary and failure handling, no JS errors). The execution environment prevented direct local HTTP/file navigation, so these were in-memory render/interaction tests; GitHub Pages deployment and remote blob readback are separately checked. An early finite-witness implementation failed on an unbounded even-median case; the high completion was corrected before release and all checks rerun.

No general code redistribution license or research DOI is asserted. Full raw-data and author clearance remain separate.
