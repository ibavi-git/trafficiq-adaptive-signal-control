# Video-Derived Demand Benchmark (61 s clip)

Evaluation only: 10 seeds (100-109); tuning seeds are excluded from this table.
Both controllers use 3 s yellow, 1 s all-red, and the same generated demand per seed.
Parameters reused from the earlier shifting/pulse tuning (adaptive: min green 10 s, max green 20 s, starvation guard 60 s, switch margin 10; max-pressure: min green 10 s, max green 25 s, switch margin 2). No tuning was done on this clip.
Controller green commitments are enforced exactly; each completed green equals the sum of its logged commitments.

| Regime | Controller | Wait mean +/- SD (s) | Time loss mean +/- SD (s) | P95 wait mean +/- SD (s) | Throughput mean +/- SD | Still in network mean +/- SD | Pending mean +/- SD | Insertion delay mean +/- SD (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| video_clip | fixed | 6.52 +/- 0.51 | 11.41 +/- 0.62 | 21.73 +/- 0.48 | 216.80 +/- 14.99 | 13.60 +/- 5.60 | 0.00 +/- 0.00 | 0.51 +/- 0.03 |
| video_clip | fixed_proportional | 3.94 +/- 0.39 | 7.58 +/- 0.53 | 22.62 +/- 2.69 | 222.50 +/- 15.37 | 7.90 +/- 3.60 | 0.00 +/- 0.00 | 0.51 +/- 0.03 |
| video_clip | adaptive | 5.05 +/- 0.45 | 9.20 +/- 0.63 | 19.80 +/- 1.35 | 221.40 +/- 15.33 | 9.00 +/- 4.14 | 0.00 +/- 0.00 | 0.51 +/- 0.03 |
| video_clip | max_pressure | 5.53 +/- 0.51 | 9.89 +/- 0.72 | 22.52 +/- 1.91 | 220.80 +/- 15.66 | 9.60 +/- 4.48 | 0.00 +/- 0.00 | 0.51 +/- 0.03 |

Adaptive beats fixed-time on average wait (5.05 s vs 6.52 s) but not fixed-proportional (3.94 s), which is told the traffic split in advance.

Demand rates come from the arrival counts of one 61 s real clip (inbound vehicles only), so they are rough estimates. Fixed-proportional green splits use those rates.
The plot's lower panel shows pending vehicles and insertion delay. Values in the table are evaluation-only run means +/- sample SD across seeds 100-109.
