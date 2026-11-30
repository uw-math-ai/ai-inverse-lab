"""Baseline: Tikhonov-regularized least squares on a truncated sine basis with a fixed regularization weight."""

import numpy as np

N_MODES = 40
LAMBDA = 1e-2


def forward_matrix(sensor_x, times, kappa, n_modes):
    """Maps sine coefficients a_k of f to u(sensor_x, times) for u_t = kappa u_xx with zero Dirichlet BCs."""
    k = np.arange(1, n_modes + 1)
    decay = np.exp(-kappa * (np.pi * k) ** 2 * times[:, None])        # (n_times, n_modes)
    spatial = np.sin(np.pi * np.outer(sensor_x, k))                    # (n_sensors, n_modes)
    return (decay[:, None, :] * spatial[None, :, :]).reshape(-1, n_modes)


def solve(problem):
    """Estimate the initial temperature f on problem["grid"] from noisy sensor readings."""
    grid = problem["grid"]
    A = forward_matrix(problem["sensor_x"], problem["times"], problem["kappa"], N_MODES)
    y = problem["observations"].reshape(-1)
    scale = np.linalg.norm(A, 2) ** 2
    coef = np.linalg.solve(A.T @ A + LAMBDA * scale * np.eye(N_MODES), A.T @ y)
    basis = np.sin(np.pi * np.outer(grid, np.arange(1, N_MODES + 1)))
    return basis @ coef
