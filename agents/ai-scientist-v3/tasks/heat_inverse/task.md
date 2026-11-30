# Goal
- Recover the unknown initial temperature profile f(x) of a one-dimensional heat equation from sparse,
  noisy sensor readings taken at later times (a severely ill-posed linear inverse problem).
- Maximize the mean reconstruction score over randomly generated problem instances.

# Physics
- u_t = kappa * u_xx on x in [0, 1], with u(0, t) = u(1, t) = 0 and u(x, 0) = f(x).
- Each instance has its own diffusivity kappa, sensor positions, observation times and noise level.
- Ground-truth profiles come from three families in equal proportion: sums of smooth bumps, piecewise-constant
  profiles with sharp edges, and smooth low-frequency profiles.

# Candidate interface
- `src/program.py` must define `solve(problem: dict) -> numpy array of shape (101,)`: the estimate of f on
  `problem["grid"]`.
- `problem` keys: `grid` (101 equally spaced points on [0, 1]), `sensor_x` (m sensor positions, m in 10..16),
  `times` (k observation times, k in 4..7), `observations` (array (k, m) of noisy u(sensor_x, times)),
  `kappa` (float), `noise_std` (float, the true standard deviation of the additive Gaussian noise).

# Score
- For each instance, relative L2 error e = ||f_hat - f|| / ||f|| on the grid; instance score = max(0, 1 - e).
- `combined_score` = mean instance score (higher is better). The output is correct when every estimate is
  finite with shape (101,) and all instances finish within 300 seconds in total.
- The search split and the held-out final split use disjoint instances.

# Constraints
- Python standard library, numpy, scipy and scikit-learn only. Deterministic code preferred.
