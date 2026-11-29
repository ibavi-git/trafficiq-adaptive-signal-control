# Fixed-Time vs Adaptive Benchmark

Evaluation only: 10 seeds (100-109); tuning seeds are excluded from this table.
Both controllers use 3 s yellow, 1 s all-red, and the same generated demand per seed.
Adaptive parameters selected using tuning seeds only: min green 10 s, max green 30 s, starvation guard 60 s.
Controller green commitments are enforced exactly; each completed green equals the sum of its logged commitments.

| Regime | Controller | Wait mean +/- SD (s) | Time loss mean +/- SD (s) | P95 wait mean +/- SD (s) | Throughput mean +/- SD | Paired fixed-adaptive wait (s) | Switches/run | Mean green (s) | Lost-time share | Inserted/finished/active/pending | Insertion delay (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| balanced_low | fixed | 6.44 +/- 0.37 | 10.93 +/- 0.57 | 21.88 +/- 0.58 | 278.70 +/- 17.77 | - | 37.00 | 20.00 | 0.164 | 293.0/278.7/14.3/0.0 | 0.50 |
| balanced_low | fixed_proportional | 6.44 +/- 0.37 | 10.93 +/- 0.57 | 21.88 +/- 0.58 | 278.70 +/- 17.77 | - | 37.00 | 20.00 | 0.164 | 293.0/278.7/14.3/0.0 | 0.50 |
| balanced_low | adaptive | 7.56 +/- 0.63 | 11.96 +/- 0.79 | 26.26 +/- 1.04 | 281.20 +/- 18.86 | -1.12 +/- 0.63 | 28.70 | 27.04 | 0.127 | 293.0/281.2/11.8/0.0 | 0.50 |

**balanced_low: adaptive did not improve paired wait by -1.12 s (fixed minus adaptive).**
| balanced_peak | fixed | 8.88 +/- 0.44 | 16.27 +/- 0.65 | 23.13 +/- 0.32 | 1132.10 +/- 26.39 | - | 37.00 | 20.00 | 0.164 | 1183.8/1132.1/51.7/0.0 | 0.52 |
| balanced_peak | fixed_proportional | 8.88 +/- 0.44 | 16.27 +/- 0.65 | 23.13 +/- 0.32 | 1132.10 +/- 26.39 | - | 37.00 | 20.00 | 0.164 | 1183.8/1132.1/51.7/0.0 | 0.52 |
| balanced_peak | adaptive | 10.84 +/- 0.25 | 18.14 +/- 0.36 | 29.90 +/- 0.32 | 1131.90 +/- 28.09 | -1.96 +/- 0.49 | 28.00 | 28.12 | 0.124 | 1183.8/1131.9/51.9/0.0 | 0.52 |

**balanced_peak: adaptive did not improve paired wait by -1.96 s (fixed minus adaptive).**
| asymmetric | fixed | 22.63 +/- 1.40 | 37.90 +/- 2.28 | 40.90 +/- 0.32 | 999.40 +/- 17.71 | - | 37.00 | 20.00 | 0.164 | 1074.8/999.4/75.4/108.5 | 30.41 |
| asymmetric | fixed_proportional | 7.54 +/- 0.85 | 14.66 +/- 1.13 | 31.85 +/- 2.93 | 1135.10 +/- 26.88 | - | 37.00 | 20.27 | 0.164 | 1183.3/1135.1/48.2/0.0 | 0.55 |
| asymmetric | adaptive | 15.03 +/- 1.00 | 24.01 +/- 1.31 | 34.65 +/- 3.68 | 1112.50 +/- 25.70 | 7.59 +/- 1.82 | 24.30 | 32.05 | 0.108 | 1176.6/1112.5/64.1/6.7 | 2.57 |

**asymmetric: adaptive improved paired wait by 7.59 s (fixed minus adaptive).**

The proportional baseline preserves the 40-second green cycle and allocates its green time in proportion to known regime demand.
Lower wait/time-loss/lost-time is better; higher throughput is better. Counts and insertion delay are per-run means.
