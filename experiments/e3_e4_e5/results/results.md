# Results: E3 (Missingness), E4 (Online Calibration), and E5 (Cross-Domain Profiles)

Protocol: `1.0+A6` (`11d50235be1dfe81892c2090c5e5dbf0ed8d93054ea9b9b01b6fb86db91d0e2c`). Seeds: eval `1..10`, cal `101..105`, fit `201..203`.

## Verdicts

| Experiment | Criterion | Result | Verdict |
|---|---|---|---|
| E3 (S6 missingness) | F1(25%) / F1(0%) >= 0.70 | ratio = 1.000 | SUPPORTED |
| E4 (S4 online ACI) | Relative calibration error <= 0.25 | err = 0.923 (emp 0.0385 vs 0.0200) | REJECTED |
| E5 (RQ2 profiles) | Each domain F1 >= 0.80 * generic | smart-city: 0.883, automotive: 1.002, it-infra: 0.898 | SUPPORTED |

## Note
Simulated evidence only (ADR-0007). No novelty or real-world transfer claim.
