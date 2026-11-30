"""Offline-mock candidate: Tikhonov on a sine basis with a smoothness-weighted penalty and the regularization
weight chosen by Morozov's discrepancy principle using the known noise level."""

import numpy as np

N_MODES = 40
LAMBDA_GRID = np.logspace(-8, 1, 46)


def forward_matrix(sensor_x, times, kappa, n_modes):
    """Maps sine coefficients a_k of f to u(sensor_x, times) for u_t = kappa u_xx with zero Dirichlet BCs."""
    k = np.arange(1, n_modes + 1)
    decay = np.exp(-kappa * (np.pi * k) ** 2 * times[:, None])
    spatial = np.sin(np.pi * np.outer(sensor_x, k))
    return (decay[:, None, :] * spatial[None, :, :]).reshape(-1, n_modes)


def discrepancy_lambda(A, y, weights, noise_std):
    """Largest lambda whose residual norm stays within the expected noise norm (Morozov)."""
    target = 1.05 * noise_std * np.sqrt(len(y))
    scale = np.linalg.norm(A, 2) ** 2
    gram, rhs, penalty = A.T @ A, A.T @ y, np.diag(weights)
    best = LAMBDA_GRID[0]
    for lam in LAMBDA_GRID:
        coef = np.linalg.solve(gram + lam * scale * penalty, rhs)
        if np.linalg.norm(A @ coef - y) <= target:
            best = lam
    return best


def solve(problem):
    grid = problem["grid"]
    A = forward_matrix(problem["sensor_x"], problem["times"], problem["kappa"], N_MODES)
    y = problem["observations"].reshape(-1)
    weights = (np.arange(1, N_MODES + 1) / N_MODES) ** 2 + 1e-3
    lam = discrepancy_lambda(A, y, weights, problem["noise_std"])
    scale = np.linalg.norm(A, 2) ** 2
    coef = np.linalg.solve(A.T @ A + lam * scale * np.diag(weights), A.T @ y)
    basis = np.sin(np.pi * np.outer(grid, np.arange(1, N_MODES + 1)))
    return basis @ coef
