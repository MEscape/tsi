# Results: Experiment E2 (RQ1, RQ1b, RQ3 and Gate 4)

Protocol: v1.0 + A6 (`11d50235be1dfe81892c2090c5e5dbf0ed8d93054ea9b9b01b6fb86db91d0e2c`). Code revision: `2c86d47e2c2cdd2679b3c359b16c698d7fa064c4`.
Python: `3.12.15` on `Windows-11-10.0.26200-SP0`. `uv.lock`: `b6a417749b69c3fd10a08fed29841c870627d2aee33a047b36c338987cde9b30`.
Seeds: fit `201..205`, calibration `101..110`, evaluation `1..30`.
Strongest static baseline (A2/A3): **varx** (`m2x-varx-residual`).

## Pre-registered Gate 4 Verdict

| Hypothesis / Check | Result | Verdict |
|---|---|---|
| ADR-0013 Context leakage (S3a / S3b AUROC < 0.55) | 0.514 / 0.514 | PASS |
| S-03 M0 single-channel FAR-RC on S2 (informative) | 0.289 | informative |
| RQ1 / H1 (FAR-RC >= 30% lower, CI>0, delay<=+10%, recall>=-0.02) | FAR-RC 0.178 vs 2.800 (93.7% reduction; CI [2.522, 2.722]); delay 107 vs 52; recall 0.983 vs 1.000 | REJECTED |
| RQ1b (No-context ablation loses >= 50% FAR-RC gain) | ablation FAR-RC 2.956 (lost 105.9%) | SUPPORTED |
| RQ3 (M3 beats M1, M2, M2r, VARX on Localisation F1, CI>0) | vs m1: +0.327 [0.299, 0.357], vs m2: +0.409 [0.381, 0.440], vs m2r: +0.130 [0.103, 0.158], vs varx: +0.118 [0.090, 0.148] | SUPPORTED |
| **Gate 4** | **ADR-0007 stop rule** | **STOP_OR_REFRAME** |

## Summary by Scenario (Calibrated Operating Point)

| Scenario | Detector | Calibrated Thresh | Recall | Mean F1 | Mean FAR/1000 | Mean FAR-RC | Median Delay | Mean ARL0 | Mean ARL1 |
|---|---|---|---|---|---|---|---|---|---|
| S2 | m0 | 3.911 | - | - | 0.83 | 0.289 | - | 1274 | - |
| S2 | m1 | 0.594 | - | - | 7.92 | 4.811 | - | 25 | - |
| S2 | m2 | 0.696 | - | - | 0.53 | 0.100 | - | 1329 | - |
| S2 | m2r | 0.274 | - | - | 2.76 | 2.956 | - | 10 | - |
| S2 | varx | 0.272 | - | - | 2.64 | 2.800 | - | 10 | - |
| S2 | m3 | 0.234 | - | - | 1.53 | 0.178 | - | 172 | - |
| S2 | m3_no_ctx | 0.274 | - | - | 2.76 | 2.956 | - | 10 | - |
| S2-ramp(50) | m0 | 3.911 | - | - | 0.79 | 0.233 | - | 1360 | - |
| S2-ramp(50) | m1 | 0.594 | - | - | 6.78 | 3.478 | - | 28 | - |
| S2-ramp(50) | m2 | 0.696 | - | - | 0.54 | 0.111 | - | 1339 | - |
| S2-ramp(50) | m2r | 0.274 | - | - | 2.71 | 2.889 | - | 10 | - |
| S2-ramp(50) | varx | 0.272 | - | - | 2.65 | 2.822 | - | 10 | - |
| S2-ramp(50) | m3 | 0.234 | - | - | 1.84 | 0.600 | - | 139 | - |
| S2-ramp(50) | m3_no_ctx | 0.274 | - | - | 2.71 | 2.889 | - | 10 | - |
| S3a | m0 | 3.911 | 0.000 | 0.000 | 0.83 | 0.289 | - | - | - |
| S3a | m1 | 0.594 | 0.633 | 0.073 | 7.84 | 4.700 | 89 | - | 86 |
| S3a | m2 | 0.696 | 0.000 | 0.000 | 0.50 | 0.100 | - | - | - |
| S3a | m2r | 0.274 | 1.000 | 0.275 | 2.73 | 2.856 | 58 | - | 58 |
| S3a | varx | 0.272 | 1.000 | 0.289 | 2.58 | 2.678 | 58 | - | 58 |
| S3a | m3 | 0.234 | 1.000 | 0.416 | 1.57 | 0.178 | 108 | - | 110 |
| S3a | m3_no_ctx | 0.274 | 1.000 | 0.275 | 2.73 | 2.856 | 58 | - | 58 |
| S3b | m0 | 3.911 | 0.000 | 0.000 | 0.82 | 0.278 | - | - | - |
| S3b | m1 | 0.594 | 0.733 | 0.091 | 7.69 | 4.522 | 11 | - | 21 |
| S3b | m2 | 0.696 | 0.000 | 0.000 | 0.47 | 0.089 | - | - | - |
| S3b | m2r | 0.274 | 1.000 | 0.284 | 2.60 | 2.733 | 52 | - | 44 |
| S3b | varx | 0.272 | 1.000 | 0.293 | 2.51 | 2.622 | 21 | - | 35 |
| S3b | m3 | 0.234 | 0.967 | 0.403 | 1.57 | 0.211 | 103 | - | 102 |
| S3b | m3_no_ctx | 0.274 | 1.000 | 0.284 | 2.60 | 2.733 | 52 | - | 44 |

## What these numbers do and do not show

- **Simulated evidence only:** results confirm an established multimode-monitoring principle (ADR-0007 amendment) inside TSI's synthetic AR(1) Gaussian simulator. They are not real-world evidence and make no novelty claim.
- **Historical clean references:** M3 and VARX used clean mode references fitted on disjoint seeds `201..205`, separate from calibration (`101..110`) and evaluation (`1..30`). Performance on previously unseen modes without historical clean data is not tested here.
- **Contemporaneous coupling only:** S2/S3 couple channels instantaneously (lag 0), so lag-coefficient detectors (M2) remain blind by construction (ADR-0012).
