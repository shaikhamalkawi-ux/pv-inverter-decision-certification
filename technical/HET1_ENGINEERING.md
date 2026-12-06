# HET-1: heterogeneous PV network and retrieval frontier

**Executed prospective synthetic validation, candidate research extension (not an adopted manuscript result).**

## Scope and provenance

The earlier six-unit pilot remains unchanged: all 73,728 paired prefixes tie for both certificate counts and identities. An exact post hoc odd-peer analysis further finds 1,218 initially measured target–mask cases where some retrieval prefixes can differ in low certification, all in the temperature-contrast scenario. Thus the actual fixed order's equality with the oracle does not prove general order invariance. The derivation and exhaustive audit are in `results/het1/pilot_null_audit.py` and `results/het1/pilot_null_audit.json`; the original solver readings used by that audit are in `results/het1/prior_pilot_physical.zip`.

HET-1 was frozen before execution at [7542126629fe](https://github.com/shaikhamalkawi-ux/pv-inverter-decision-certification/tree/7542126629fe6ed81dacf6196cfd2af1e78d59e8). See [design](https://github.com/shaikhamalkawi-ux/pv-inverter-decision-certification/blob/7542126629fe6ed81dacf6196cfd2af1e78d59e8/simulation/HET1_DESIGN.md), [run](https://github.com/shaikhamalkawi-ux/pv-inverter-decision-certification/actions/runs/47665125627), and the preserved result artifact. Models: balanced artificial 4.16-kV trunk, groups of up to six 480-V inverters through 500-kVA transformers; nameplates 25–75 kVA. Sizes 6, 7, 12, 13, 24, 25; four deterministic stress scenarios, 24 solved snapshots each. Six-decimal nameplate normalization (not the original training scales), fixed activity floor 0.1 and low ratio 0.95. Every mask for 6/7; for larger fleets, empty/full and 12 seeded masks at four missing counts. All policies share masks and successful same-snapshot read counts. Only initially measured targets are scored. Both normalized and raw-kW ordering are offline oracles, not live schedulers. Previous complete-snapshot ordering assumes those values are available; first clock uses ID order. No simulated communication failures, latency or thermal feasibility. Results are dependent descriptive comparisons, not independent statistical trials.

## Electrical and computational checks

- 576/576 converged AC solutions, 8,352 PV readings, 37,632 masks; 6,209,280 certificate checks and 3,483,471 successive-prefix identity checks without violation.
- Power balance maximum absolute residual 0.0004660331 kW; local bus voltage range 0.98843771–1.00836110 pu. None of the checked snapshots exceeds the descriptive 0.95–1.05 pu band. This does not establish physical feeder design feasibility.
- Full-state classes: 696 inactive, 5,427 active-not-low, 2,229 active-low; these are reference relative decisions, not fault truth.
- 5,536 coverage rows and 4,152 comparison rows reproduced by a distinct direct finite-completion median calculation on exported AC readings; same aggregation and mask registry. This is not a second independent electrical solver.
- Original artifact SHA-256 `aa19ea38926180c8626c7f2b95887b563b9c7c00030f122ae660c962a7254d9d`; all 33 internal files verified.

## Matched-prefix comparisons

Each baseline has 318,144 snapshot–mask–read-prefix comparisons. Counts include ties at zero reads/exhaustion and zero initially measured targets. A gain/loss means the normalized-value oracle certifies more/fewer labels than the indicated baseline at the same prefix length, not more/fewer correct physical fault detections.

| Baseline | Low gain | Low tie | Low loss | All gain | All tie | All loss | Low gain and All loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed_id | 31,590 | 286,554 | 0 | 24,603 | 278,593 | 14,948 | 2,406 |
| raw_kw_oracle | 11,958 | 306,186 | 0 | 10,272 | 302,258 | 5,614 | 577 |
| lagged_complete | 6,210 | 311,934 | 0 | 5,309 | 311,035 | 1,800 | 235 |

The normalized oracle weakly includes every comparator's low-certificate identities at every tested prefix, consistent with the existing low-only theorem. In heterogeneous-nameplate conditions, sorting hidden values by raw kW is not equivalent to sorting normalized contributions. The 11,958 low-count gains versus the raw-kW oracle, together with 5,614 All-count losses, make the implementation scale and objective distinction concrete. This is finite synthetic evidence, not a new optimality theorem or evidence of actual read-cost savings. The 2,406 mixed-direction comparisons against fixed ID specifically show that gains in the low count do not guarantee All-count gains. Cross-policy All differences are not losses of already issued labels in a single compatible-read sequence.

## Reproduce and inspect

Use the frozen Python source and its workflow, or install `opendssdirect.py==0.9.1` (DSS C-API 0.14.5 at execution) and run `python simulation/heterogeneity.py`. The result ZIP includes all 24 DSS models, exact numerical outputs, the registry, and verification/environment records. Extract into `pilot-output` and run `python simulation/heterogeneity.py --audit-only` to replay labels and aggregate counts without a physical solver. The HTML explorer displays exact counts and rounded electrical values; it does not rerun OpenDSS in the browser. Prior manuscript and empirical evidence remain unchanged; do not promote this synthetic extension without author review.

Model and API references: [OpenDSSDirect.py 0.9.1 package reference](https://dss-extensions.org/OpenDSSDirect.py/opendssdirect.html); [DSS-Extensions PVSystem format](https://dss-extensions.org/dss-format/PVSystem.html); [DSS-Extensions transformer format](https://dss-extensions.org/dss-format/Transformer.html).
