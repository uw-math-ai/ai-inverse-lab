# Larger hidden-q reconstruction tests

Ten exact-data reconstructions passed: five graph families, each at a partial and full horizon.

The inverse received only graph weights, observed vertices, observed q, and first-hit data. The hidden q values were used only to generate data and evaluate estimates. All arithmetic was rational. Edge weights were 1/8 and q[x] = capacity[x] * ((3*x+1)%7)/8, giving nonzero hidden potentials.

| Graph | Vertices | Observed | T | Values supplied | Hidden recovered | Squared error | Bound | Inverse time (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| path-8 (partial) | 8 | 1 | 4 | 7 | 3/7 | 765/4096 | 157/256 | 0.0005 |
| path-8 (full) | 8 | 1 | 8 | 15 | 7/7 | 0 | 0 | 0.0016 |
| path-16 (partial) | 16 | 1 | 8 | 15 | 7/15 | 315/1024 | 301/256 | 0.0023 |
| path-16 (full) | 16 | 1 | 16 | 31 | 15/15 | 0 | 0 | 0.0168 |
| path-24 (partial) | 24 | 1 | 12 | 23 | 11/23 | 637/1024 | 445/256 | 0.0084 |
| path-24 (full) | 24 | 1 | 24 | 47 | 23/23 | 0 | 0 | 0.0667 |
| ladder-2x6 (partial) | 12 | 6 | 3 | 180 | 2/6 | 569/4096 | 111/256 | 0.0018 |
| ladder-2x6 (full) | 12 | 6 | 7 | 468 | 6/6 | 0 | 0 | 0.0085 |
| ladder-2x10 (partial) | 20 | 10 | 5 | 900 | 4/10 | 447/2048 | 161/256 | 0.0109 |
| ladder-2x10 (full) | 20 | 10 | 11 | 2100 | 10/10 | 0 | 0 | 0.0567 |

The full-horizon cases recovered every q coordinate exactly. At partial horizons, recovered coordinates were exact and the measured squared error met the stated bound.

These tests exercise larger exact-data inputs, up to 24 vertices and 47 time steps. They do not test stability under Monte Carlo noise or establish performance for substantially larger graphs. The saved empirical tensor from forwardSimulation is rejected by the algorithm's exact symmetry check.

[Machine-readable results](results.json) · [Reproducible validation code](../../q_large_validation.py)
