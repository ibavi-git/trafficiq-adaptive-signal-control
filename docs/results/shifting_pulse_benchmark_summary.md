# Shifting and Pulse Demand Benchmark

Evaluation only: 10 seeds (100-109); tuning seeds are excluded from this table.
Both controllers use 3 s yellow, 1 s all-red, and the same generated demand per seed.
Adaptive parameters selected using tuning seeds only: min green 10 s, max green 20 s, starvation guard 60 s, switch margin 10.
Max-pressure parameters selected using tuning seeds only: min green 10 s, max green 25 s, switch margin 2.
Controller green commitments are enforced exactly; each completed green equals the sum of its logged commitments.

| Regime | Controller | Wait mean +/- SD (s) | Time loss mean +/- SD (s) | P95 wait mean +/- SD (s) | Throughput mean +/- SD | Still in network mean +/- SD | Pending mean +/- SD | Insertion delay mean +/- SD (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| shifting | fixed | 22.01 +/- 1.02 | 36.84 +/- 1.64 | 40.80 +/- 0.42 | 1053.80 +/- 24.39 | 81.10 +/- 2.88 | 48.80 +/- 27.37 | 13.04 +/- 3.37 |
| shifting | fixed_proportional | 22.01 +/- 1.02 | 36.84 +/- 1.64 | 40.80 +/- 0.42 | 1053.80 +/- 24.39 | 81.10 +/- 2.88 | 48.80 +/- 27.37 | 13.04 +/- 3.37 |
| shifting | adaptive | 9.95 +/- 1.79 | 18.30 +/- 2.83 | 26.52 +/- 3.68 | 1117.70 +/- 29.66 | 58.50 +/- 9.54 | 7.50 +/- 21.29 | 1.29 +/- 1.91 |
| shifting | max_pressure | 10.49 +/- 0.90 | 23.03 +/- 1.73 | 22.00 +/- 0.82 | 1118.00 +/- 24.70 | 61.90 +/- 8.06 | 3.80 +/- 4.85 | 1.70 +/- 0.92 |

**shifting: adaptive beats fixed average wait (9.95 s vs 22.01 s).**
| pulse | fixed | 15.09 +/- 0.74 | 26.53 +/- 1.16 | 35.30 +/- 1.57 | 1125.30 +/- 26.60 | 54.10 +/- 13.87 | 1.80 +/- 3.16 | 1.17 +/- 0.17 |
| pulse | fixed_proportional | 15.26 +/- 0.84 | 26.76 +/- 1.37 | 36.12 +/- 1.74 | 1123.80 +/- 26.21 | 56.80 +/- 15.61 | 0.60 +/- 1.58 | 1.20 +/- 0.21 |
| pulse | adaptive | 7.52 +/- 0.85 | 16.15 +/- 1.41 | 21.40 +/- 1.07 | 1127.70 +/- 25.99 | 51.00 +/- 13.52 | 2.50 +/- 3.47 | 1.04 +/- 0.21 |
| pulse | max_pressure | 9.44 +/- 1.93 | 21.95 +/- 3.33 | 23.40 +/- 5.32 | 1116.00 +/- 27.23 | 59.30 +/- 19.18 | 5.90 +/- 12.00 | 1.17 +/- 0.49 |

**pulse: adaptive beats fixed average wait (7.52 s vs 15.09 s).**

Both new presets have the same total expected arrival volume as balanced peak. Fixed-proportional green splits use each regime's whole-run average demand.
The plot's lower panel shows pending vehicles and insertion delay. Values in the table are evaluation-only run means +/- sample SD across seeds 100-109.
