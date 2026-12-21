"""Relative pose constraints from neighboring Spirula DVR image matches."""

import multiprocessing as mp
import os
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from dvr_features import read_matches, read_xy


def _rays(path, K, D):
    xy = read_xy(path).astype(np.float64)
    p = cv2.fisheye.undistortPoints(xy[:, None], K, D).reshape(-1, 2)
    ray = np.column_stack((p, np.ones(len(xy))))
    ray /= np.linalg.norm(ray, axis=1)[:, None]
    return ray


def _estimate(a, b):
    # b = normalize(depth * R @ a + t). Inputs are unit forward rays, not pixels.
    good = (a[:, 2] > 0.08) & (b[:, 2] > 0.08)
    a = a[good]
    b = b[good]
    if len(a) < 15:
        return None
    sel = slice(None, None, max(1, len(a) // 180))
    u, v = a[sel], b[sel]
    E, _ = cv2.findEssentialMat(
        u[:, :2] / u[:, 2:],
        v[:, :2] / v[:, 2:],
        1.0,
        (0.0, 0.0),
        cv2.RANSAC,
        0.995,
        0.006,
        70,
    )
    if E is None:
        return None
    r1, r2, trans = cv2.decomposeEssentialMat(E[:3])
    R = r1 if np.sum((u @ r1.T) * v) > np.sum((u @ r2.T) * v) else r2
    t = trans[:, 0].copy()
    for _ in range(5):
        u = a @ R.T
        ep = np.cross(u, b)
        ua, vb = u @ t, b @ t
        inv = 1.0 / np.sqrt(np.maximum(0.01, 2 - ua**2 - vb**2))
        err = ep @ t * inv
        # Angular Sampson errors, robustly reweighted on the rotation and
        # translation-direction tangent spaces. The parallel component of
        # the translation update is constrained to zero.
        J = np.column_stack((ua[:, None] * b - np.sum(u * b, axis=1)[:, None] * t, ep))
        w = inv / (1 + (err / 0.0025) ** 2)
        normal = (w[:, None] * J).T
        H = normal @ (inv[:, None] * J)
        H[3:, 3:] += np.outer(t, t)
        H.flat[::7] += 1e-7
        step = np.linalg.solve(H, -normal @ err)
        R = cv2.Rodrigues(step[:3])[0] @ R
        t += step[3:]
        t /= np.linalg.norm(t)
        if step @ step < 1e-9:
            break
    u = a @ R.T
    inliers = np.abs(err) < 0.004
    if inliers.sum() < max(12, len(a) * 0.45):
        return None
    # Project t onto the part of b perpendicular to R @ a. This tests
    # positive depth without triangulating each feature separately.
    flow = (b @ t - (u @ t) * np.sum(u * b, axis=1))[inliers]
    if abs(np.median(flow)) < 0.0015 or abs(np.mean(np.sign(flow))) < 0.50:
        return R, np.full(3, np.nan)
    if np.median(flow) < 0:
        t *= -1.0
    return R, -R.T @ t


def screen_directions(i, j, rotations, directions):
    """Discard ambiguous translations inconsistent with nearby camera motion.

    At either end of a short-baseline edge, all incident edges estimate the
    same instantaneous direction of flight up to ordinary path curvature.
    This comparison does not constrain the pilot's roll, pitch or yaw.
    """
    if not len(i):
        return directions.copy()
    n = int(max(i.max(), j.max())) + 1
    max_step = int(np.max(j - i))
    if max_step < 2:
        return directions.copy()
    by_frame = np.full((n, 2 * max_step, 3), np.nan)
    target = (rotations @ directions[:, :, None])[:, :, 0]
    by_frame[i, j - i - 1] = directions
    by_frame[j, max_step + j - i - 1] = target
    cosine = np.concatenate(
        (
            np.einsum("ijk,ik->ij", by_frame[i], directions),
            np.einsum("ijk,ik->ij", by_frame[j], target),
        ),
        axis=1,
    )
    # Remove self-votes. Near a turn the two closest estimates are more
    # representative than the mean over an entire six-frame window.
    valid = np.sum(np.isfinite(cosine), axis=1) - 2
    support = np.sum(cosine > np.cos(np.deg2rad(15.0)), axis=1) - 2
    result = directions.copy()
    result[(support < 2) | (support < valid * 0.35)] = np.nan
    return result


_BLOCK_FRAMES = 128
_MAX_WORKERS = 4


def _worker_count(workers, frames):
    if workers is None:
        workers = int(os.environ.get("FPV_MOTION_WORKERS", "1"))
    if type(workers) is not int or not 1 <= workers <= _MAX_WORKERS:
        raise ValueError(f"Expected FPV_MOTION_WORKERS between 1 and {_MAX_WORKERS}")
    if workers == 1:
        return 1
    available = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    if hasattr(os, "sched_getaffinity"):
        available = min(available, len(os.sched_getaffinity(0)))
    blocks = max(1, (frames + _BLOCK_FRAMES - 1) // _BLOCK_FRAMES)
    return min(workers, max(1, available), blocks)


def _solve_block(job):
    # The earlier frame owns each pair. The path window includes the next
    # block's first 'steps' frames, so no constraint is lost at a boundary.
    start, links, paths, K, D = job
    cache = {}
    result = []
    for i, near in enumerate(links, start):
        for j, match in near:
            for k in (i, j):
                if k not in cache:
                    cache[k] = _rays(paths[k - start], K, D)
            pose = _estimate(cache[i][match[:, 0]], cache[j][match[:, 1]])
            if pose is not None:
                result.append((i, j, pose[0], pose[1]))
        cache.pop(i, None)
    return result


def _parallel_init():
    # Do not change the hosting application's global OpenCV settings.
    cv2.setNumThreads(1)


def _batches(links, paths, K, D, steps, workers):
    if workers == 1:
        yield _solve_block((0, links, paths, K, D))
        return
    size = _BLOCK_FRAMES
    jobs = (
        (i, links[i : i + size], paths[i : i + size + steps], K, D)
        for i in range(0, len(links), size)
    )
    # Spawn avoids inheriting GPU and thread-pool state from the host process.
    # map yields in submission order even if later blocks finish first.
    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=mp.get_context("spawn"),
        initializer=_parallel_init,
    ) as pool:
        yield from pool.map(_solve_block, jobs)


def motion_edges(ws, cal, *, steps=3, workers=None):
    """Return times in ms, i, j, R_ji, and the direction to C_j expressed in camera i.

    R_ji transforms column vectors from camera i into camera j. Translation
    is a unit vector, or NaN when poorly conditioned. Times include frames
    without matches; consult i and j for the actual edges. The default is a
    single process. Pass workers or set FPV_MOTION_WORKERS=1..4 to opt in.
    Cap BLAS/OMP threads at one before launching a multi-process host.
    """
    ws = Path(ws)
    names, _, pairs = read_matches(ws / "matches.bin")
    frames = []
    for k, name in enumerate(names):
        match = re.fullmatch(r"dvr/f\d+_t(\d+)", name)
        if match:
            frames.append((int(match[1]), k))
    frames.sort()
    t_ms = np.array([ts for ts, _ in frames], dtype=np.int64)
    if not len(t_ms) or np.any(np.diff(t_ms) <= 0):
        raise ValueError("Expected distinct timestamps for DVR frames")
    workers = _worker_count(workers, len(frames))
    index = {k: i for i, (_, k) in enumerate(frames)}
    links = [[] for _ in frames]
    for x, y, _, m in pairs:
        if x not in index or y not in index:
            continue
        i, j = index[x], index[y]
        if i > j:
            i, j, m = j, i, m[:, ::-1]
        if j - i <= steps and t_ms[j] - t_ms[i] <= 200:
            links[i].append((j, m))
    K = np.array(
        [[cal["fx"], 0, cal["cx"]], [0, cal["fy"], cal["cy"]], [0, 0, 1]], np.float64
    )
    D = np.array(cal["k"], np.float64)
    paths = [ws / "features" / (names[k] + ".bin") for _, k in frames]
    ii, jj, rotations, dirs = [], [], [], []
    for batch in _batches(links, paths, K, D, steps, workers):
        for i, j, rot, direction in batch:
            ii.append(i)
            jj.append(j)
            rotations.append(rot)
            dirs.append(direction)
    ii, jj = np.array(ii, np.int32), np.array(jj, np.int32)
    rotations = np.array(rotations, np.float64).reshape(-1, 3, 3)
    dirs = np.array(dirs, np.float64).reshape(-1, 3)
    return t_ms, ii, jj, rotations, screen_directions(ii, jj, rotations, dirs)
