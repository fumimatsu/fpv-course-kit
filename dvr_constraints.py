"""Robustly couple absolute fixed-map anchors and short baseline DVR motion."""

import numpy as np
from scipy.sparse import csr_matrix, diags, eye, kron
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial.transform import Rotation, Slerp


class InsufficientCoverage(ValueError):
    """The fixed map did not supply enough spatial or temporal support."""


def blocks(values):
    """Stack small independent 3D linear transforms on the diagonal."""
    n = len(values)
    cols = np.repeat(np.arange(0, n * 3, 3, dtype=np.int32), 3)[:, None] + np.arange(
        3, dtype=np.int32
    )
    return csr_matrix(
        (values.ravel(), cols.ravel(), np.arange(0, 9 * n + 1, 3)), shape=(3 * n, 3 * n)
    )


def difference(n, i, j):
    rows = np.arange(len(i))
    ones = np.ones(len(i))
    return csr_matrix(
        (np.r_[-ones, ones], (np.r_[rows, rows], np.r_[i, j])), shape=(len(i), n)
    )


def rotation_fit(t, i, j, rot, anchors, w):
    """Chordal rotation averaging with robust weights, solved for world-to-camera matrices."""
    n = len(t)
    s = eye(n, format="csr")
    A = kron(s[j], np.eye(3), format="csr") - blocks(rot) @ kron(
        s[i], np.eye(3), format="csr"
    )
    target = anchors.transpose((0, 2, 1)).reshape(3 * n, 3)
    wa = w.copy()
    wr = np.full(len(i), 5.0)
    for it in range(5):
        P = diags(np.repeat(wa, 3))
        lhs = P + A.T @ diags(np.repeat(wr, 3)) @ A + eye(n * 3) * 1e-8
        sol = spsolve(lhs, P @ target).reshape(-1, 3, 3)
        u, _, vt = np.linalg.svd(sol)
        u[:, :, 2] *= np.sign(np.linalg.det(u @ vt))[:, None]
        X = (u @ vt).reshape(3 * n, 3)
        # Frobenius norm is approximately sqrt(2) times the angle in radians.
        residual = np.linalg.norm((A @ X).reshape(-1, 9), axis=1)
        error = np.linalg.norm((X - target).reshape(-1, 9), axis=1)
        wr = 12.0 / (1 + (residual / 0.037) ** 2)
        wa = w / (1 + (error / (0.15 if it == 0 else 0.06)) ** 2)
    R = X.reshape(n, 3, 3).transpose(0, 2, 1)
    # Unsupported connected components have no absolute frame of reference.
    # Do not interpret the SVD of a zero block as an observed identity pose.
    graph = csr_matrix((np.ones(len(i)), (i, j)), shape=(n, n))
    _, labels = connected_components(graph, directed=False)
    valid = np.bincount(labels, weights=w)[labels] > 0
    if not valid.all():
        times = t[valid]
        if len(times) < 2 or times[0] - t[0] > 0.2 or t[-1] - times[-1] > 0.2:
            raise InsufficientCoverage("Unobserved rotation at a recording boundary")
        runs = np.split(
            np.flatnonzero(~valid), np.where(np.diff(np.flatnonzero(~valid)) > 1)[0] + 1
        )
        if any(t[g[-1]] - t[g[0]] > 0.20 for g in runs):
            raise InsufficientCoverage("Unobserved camera rotation interval")
        R[~valid] = Slerp(times, Rotation.from_matrix(R[valid]))(
            np.clip(t[~valid], times[0], times[-1])
        ).as_matrix()
    # Do not mistake a real roll for a broken link. Only repair a brief jump
    # if every independent link across it disagrees with the fitted poses.
    free = valid & (w == 0)
    change = Rotation.from_matrix(R[:-1].transpose(0, 2, 1) @ R[1:]).magnitude()
    links = Rotation.from_matrix(R[j] @ rot @ R[i].transpose(0, 2, 1)).magnitude()
    bad = np.zeros(n, dtype=bool)
    for k in np.flatnonzero(
        free[1:] & free[:-1] & (np.diff(t) < 0.05) & (change > np.deg2rad(30.0))
    ):
        residuals = links[(i <= k) & (j > k)]
        if len(residuals) >= 2 and residuals.min() > np.deg2rad(15.0):
            slots = np.arange(max(1, k - 3), min(n - 1, k + 5))
            if t[slots[-1] + 1] - t[slots[0] - 1] < 0.35:
                bad[slots] = free[slots]
    if bad.any():
        R[bad] = Slerp(t[~bad], Rotation.from_matrix(R[~bad]))(t[bad]).as_matrix()
    return R, error


def position_fit(t, i, j, R, dirs, anchors, w, uptilt):
    """Penalize displacement perpendicular to the observed translation, preserving metric scale."""
    n = len(t)
    dt = np.diff(t)
    V = diags(1.0 / dt) @ difference(n, np.arange(n - 1), np.arange(1, n))
    acc = diags(2.0 / (dt[1:] + dt[:-1])) @ (V[1:] - V[:-1])
    jerk = diags(3.0 / (dt[2:] + dt[1:-1] + dt[:-2])) @ (acc[1:] - acc[:-1])
    regular = kron(
        acc.T @ acc / 85.0**2 + jerk.T @ jerk / 1000.0**2, np.eye(3), format="csr"
    )
    valid = np.isfinite(dirs).all(1)
    i, j = i[valid], j[valid]
    rays = (R[i] @ dirs[valid, :, None])[:, :, 0]
    M = np.eye(3) - rays[:, :, None] * rays[:, None, :]
    D = kron(difference(n, i, j), np.eye(3), format="csr")
    A = blocks(M) @ D
    # During a dive the survey may disappear for several seconds. Use
    # measured camera attitude to constrain acceleration perpendicular
    # to thrust. A linear drag term (1/s) approximates short flight arcs.
    angle = np.deg2rad(uptilt)
    up = R[1:-1, :, 2] * np.sin(angle) - R[1:-1, :, 1] * np.cos(angle)
    B = kron(acc + 0.6 * 0.5 * (V[:-1] + V[1:]), np.eye(3), format="csr")
    perp = np.eye(3) - up[:, :, None] * up[:, None, :]
    gravity = np.zeros((n - 2, 3))
    gravity[:, 2] = 9.81
    axis = perp
    wa = w.copy()
    wd = np.zeros(len(i))
    for it in range(6):
        P = diags(np.repeat(wa, 3))
        L = B.T @ blocks(axis / 3.0**2)
        lhs = (
            P + regular + A.T @ diags(np.repeat(wd, 3)) @ A + L @ B + eye(n * 3) * 1e-8
        )
        xyz = spsolve(lhs, P @ anchors.ravel() - L @ gravity.ravel()).reshape(n, 3)
        net = (B @ xyz.ravel()).reshape(-1, 3) + gravity
        axis = np.where(
            (np.sum(net * up, axis=1) < -0.1)[:, None, None], np.eye(3), perp
        )
        dist = np.linalg.norm(xyz - anchors, axis=1)
        delta = xyz[j] - xyz[i]
        length = np.linalg.norm(delta, axis=1)
        residual = np.linalg.norm((A @ xyz.ravel()).reshape(-1, 3), axis=1)
        scale = 0.09 + 0.055 * length
        wd = 1.0 / (scale**2 + (residual / 0.7) ** 2)
        wd[np.sum(delta * rays, axis=1) < -0.02] *= 0.01
        wa = w / np.sqrt(1 + (dist / (1.5 if it == 0 else 0.65)) ** 2)
    return xyz


def solve(absolute, edges, uptilt):
    ms, i, j, rot, dirs = edges
    t = ms.astype(float) / 1000.0
    if len(i) < 1 or len(absolute) < 10:
        raise ValueError("Too few motion constraints or survey poses")
    k = np.searchsorted(ms, list(absolute))
    prior = np.zeros((len(t), 3))
    ori = np.zeros((len(t), 3, 3))
    w = np.zeros(len(t))
    prior[k] = [r[0] for r in absolute.values()]
    ori[k] = [r[1] for r in absolute.values()]
    n = np.array([len(r[2]) for r in absolute.values()])
    err = np.array([r[3] for r in absolute.values()])
    w[k] = np.clip(n / 50, 0.1, 2.0) ** 1.5 / (1 + (err / 2) ** 2)
    R, angle = rotation_fit(t, i, j, rot, ori, w)
    weights = 12 * w / (1 + (angle / 0.075) ** 2)
    pos = position_fit(t, i, j, R, dirs, prior, weights, uptilt)
    return ms, pos, R, weights, np.linalg.norm(prior - pos, axis=1)
