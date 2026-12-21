"""Localize a new fisheye sequence against the existing survey, without adjusting the course."""

import re
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from dvr_features import read_matches, read_xy


def correspondences(ws, map_path):
    """Connect the same feature through neighboring frames. Vote on fixed landmark ids."""
    names, counts, pairs = read_matches(ws / "matches.bin")
    by_name = {s: i for i, s in enumerate(names)}
    dvr = [i for i, n in enumerate(names) if n.startswith("dvr/")]
    if not dvr:
        raise ValueError("No DVR in match table")
    ts = np.array([int(re.search(r"_t(\d+)$", names[i])[1]) for i in dvr])
    if not np.all(np.diff(ts) > 0):
        raise ValueError("Unordered DVR timestamps")
    offsets = np.cumsum([0] + [int(counts[i]) for i in dvr], dtype=np.int32)
    base = {i: offsets[n] for n, i in enumerate(dvr)}
    with np.load(map_path, allow_pickle=False) as ref:
        xyz, pid = ref["xyz"], ref["pid"]
        refi, idx = ref["image"], ref["idx"]
        bounds = np.searchsorted(refi, np.arange(len(ref["name"]) + 1))
        lookup = {}
        for k, stem in enumerate(ref["name"]):
            i = by_name[stem]
            table = np.full(counts[i], -1, np.int32)
            lo, hi = bounds[k : k + 2]
            table[idx[lo:hi]] = np.arange(lo, hi)
            lookup[i] = table
    edges, links = [], []
    for i, j, _, m in pairs:
        if i not in base:
            if j not in base:
                continue
            i, j, m = j, i, m[:, ::-1]
        if j in base:
            if abs(i - j) <= 16:
                edges.append(
                    m.astype(np.int32) + np.array([base[i], base[j]], np.int32)
                )
        elif j in lookup:
            ids = lookup[j][m[:, 1]]
            usable = ids >= 0
            if usable.any():
                links.append(
                    np.column_stack(
                        [m[usable, 0].astype(np.int32) + base[i], ids[usable]]
                    )
                )
    if not links:
        raise ValueError("No survey features found in recording")
    links = np.vstack(links)
    n = int(offsets[-1])
    if edges:
        edges = np.vstack(edges)
        graph = csr_matrix(
            (np.ones(len(edges), np.uint8), (edges[:, 0], edges[:, 1])), shape=(n, n)
        )
        del edges
        nc, labels = connected_components(graph, directed=False)
        del graph
    else:
        nc, labels = n, np.arange(n, dtype=np.int32)
    # Keep a single unambiguous landmark per track. Repeated matches to the
    # same 3D point in different survey photographs count towards its support.
    groups = labels[links[:, 0]]
    pids = pid[links[:, 1]]
    order = np.lexsort((pids, groups))
    g, p = groups[order], pids[order]
    starts = np.r_[0, np.flatnonzero((g[1:] != g[:-1]) | (p[1:] != p[:-1])) + 1]
    votes = np.diff(np.r_[starts, len(links)])
    g0 = g[starts]
    unique, start = np.unique(g0, return_index=True)
    totals = np.add.reduceat(votes, start)
    keep = votes * 2 > np.repeat(totals, np.diff(np.r_[start, len(votes)]))
    code = np.full(nc, -1, np.int32)
    code[g0[keep]] = links[order[starts[keep]], 1]
    # Reject merged networks, e.g. an OSD corner repeatedly matched to itself.
    code[np.bincount(labels, minlength=nc) > 120] = -1
    out = []
    for k, i in enumerate(dvr):
        sub = labels[offsets[k] : offsets[k + 1]]
        ids = code[sub]
        found = np.flatnonzero(ids >= 0)
        rows = ids[found]
        feature_path = ws / "features" / (names[i] + ".bin")
        uv = read_xy(feature_path)
        if len(uv) != counts[i]:
            raise ValueError("DVR feature table mismatch")
        _, one = np.unique(pid[rows], return_index=True)
        out.append((uv[found[one]], xyz[rows[one]]))
    return ts, out


def pnp(obs, cal):
    uv, xyz = obs
    if len(xyz) < 7:
        return None
    # RANSAC thresholds measured near the optical axis. Exclude the
    # near-horizon rays before projecting on the virtual pinhole plane.
    mat = np.array(
        [[cal["fx"], 0, cal["cx"]], [0, cal["fy"], cal["cy"]], [0, 0, 1]], float
    )
    rays = cv2.fisheye.undistortPoints(
        uv.reshape(-1, 1, 2), mat, np.asarray(cal["k"])
    ).reshape(-1, 2)
    ok = np.sum(rays * rays, axis=1) < 9.0
    pts, rs = xyz[ok].astype(float), rays[ok].astype(float)
    if len(pts) < 7:
        return None
    ret, r, t, inl = cv2.solvePnPRansac(
        pts,
        rs,
        np.eye(3),
        None,
        iterationsCount=250,
        reprojectionError=0.014,
        confidence=0.999,
        flags=cv2.SOLVEPNP_AP3P,
    )
    if not ret or inl is None or len(inl) < 7:
        return None
    valid = inl.ravel()
    for thr in (0.018, 0.009):
        r, t = cv2.solvePnPRefineLM(pts[valid], rs[valid], np.eye(3), None, r, t)
        rot = cv2.Rodrigues(r)[0]
        pc = pts @ rot.T + t.ravel()
        err = np.linalg.norm(
            np.cross(np.column_stack((rs, np.ones(len(rs)))), pc), axis=1
        )
        err /= np.maximum(1e-7, np.linalg.norm(pc, axis=1)) * np.sqrt(
            1 + np.sum(rs**2, axis=1)
        )
        valid = np.flatnonzero((err < thr) & (pc[:, 2] > 0.25))
        if len(valid) < 7:
            return None
    pos = -rot.T @ t.ravel()
    if not np.isfinite(pos).all():
        return None
    return pos, rot.T, np.flatnonzero(ok)[valid], float(np.median(err[valid]) * 386.0)


def locate(ts, obs, cal):
    with ThreadPoolExecutor(max_workers=5) as pool:
        res = list(pool.map(lambda o: pnp(o, cal), obs))
    return {int(t): r for t, r in zip(ts, res) if r is not None}
