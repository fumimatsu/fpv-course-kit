"""Index the original Spirula 360 survey in metric Z-up coordinates."""

import struct
from pathlib import Path

import numpy as np

from dvr_features import read_matches, read_xy

OBS = np.dtype([("xy", "<f8", 2), ("pid", "<i8")])
POINT = struct.Struct("<Q3d11xQ")


def selected(root, step):
    raw = (root / "sparse/0/images.bin").read_bytes()
    pos = 8
    images = {}
    for _ in range(struct.unpack_from("<Q", raw)[0]):
        image_id = struct.unpack_from("<I", raw, pos)[0]
        pos += 64
        end = raw.index(0, pos)
        name = raw[pos:end].decode().replace("\\", "/").rsplit(".", 1)[0]
        count = struct.unpack_from("<Q", raw, end + 1)[0]
        if name in images or name.lower().startswith("dvr/"):
            raise ValueError("Duplicate or reserved survey name")
        if step == 1 or int(Path(name).name) % step == 0:
            images[name] = image_id, np.frombuffer(raw, OBS, count, end + 9)
        pos = end + 9 + 24 * count
    if pos != len(raw) or not images:
        raise ValueError("Check survey model and frame step")
    return images


def build(root, step, scale):
    if step < 1 or not np.isfinite(scale) or scale <= 0:
        raise ValueError("Check step and scale")
    images = selected(root, step)
    names, counts, pairs = read_matches(root / "matches.bin")
    if not images.keys() <= set(names):
        raise ValueError("Unmatched survey names")
    masks = {
        i: np.zeros(int(counts[i]), bool) for i, n in enumerate(names) if n in images
    }
    for i, j, _, m in pairs:
        if i in masks:
            masks[i][m[:, 0]] = True
        if j in masks:
            masks[j][m[:, 1]] = True
    lookup = {names[i]: mask for i, mask in masks.items()}
    rows = []
    for i, name in enumerate(sorted(images)):
        image_id, obs = images[name]
        mask = lookup[name]
        xy = read_xy(root / "features" / (name + ".bin"))
        if len(xy) != len(mask) or not np.array_equal(xy[mask], obs["xy"]):
            raise ValueError(f"Inconsistent feature indices in {name}")
        valid = np.flatnonzero(obs["pid"] > 0)
        rows.append(
            np.column_stack(
                (
                    np.full(len(valid), i),
                    np.flatnonzero(mask)[valid],
                    obs["pid"][valid],
                    (valid << 32) | image_id,
                )
            )
        )
    image, idx, pid, tracks = np.vstack(rows).T
    xyz = (
        points_for_rows(root / "sparse/0/points3D.bin", pid, tracks.astype(np.uint64))
        * scale
    )
    if not len(pid) or not np.isfinite(xyz).all():
        raise ValueError("No valid metric points")
    return dict(
        name=sorted(images),
        xyz=xyz,
        image=image.astype(np.int32),
        idx=idx.astype(np.int32),
        pid=pid,
    )


def points_for_rows(path, pids, expected_tracks):
    """Check the reverse point tracks using image id and compact image-row number."""
    raw = path.read_bytes()
    n = struct.unpack_from("<Q", raw)[0]
    if n > len(raw) // POINT.size:
        raise ValueError("Truncated points")
    ids = np.empty(n, np.int64)
    xyz = np.empty((n, 3), np.float32)
    offsets = np.empty(n + 1, np.int64)
    pos = 8
    for i in range(n):
        pid, x, y, z, count = POINT.unpack_from(raw, pos)
        ids[i] = pid
        xyz[i] = x, y, z
        offsets[i] = pos
        pos += POINT.size + 8 * count
    offsets[n] = pos
    if pos != len(raw):
        raise ValueError("Malformed COLMAP point tracks")
    order = np.argsort(ids)
    if np.any(np.diff(ids[order]) == 0):
        raise ValueError("Duplicate point id")
    indices = np.searchsorted(ids[order], pids)
    if np.any(indices >= n):
        raise ValueError("Invalid point id")
    rows = order[indices]
    if not np.array_equal(ids[rows], pids) or not np.isfinite(xyz[rows]).all():
        raise ValueError("Invalid 3D point reference")
    # The records are unaligned. View each track tuple as a little-endian
    # uint64 at its byte offset, compact row in the high 32 bits.
    packed = np.ndarray((len(raw) - 7,), dtype="<u8", buffer=raw, strides=(1,))
    remaining = np.arange(len(rows))
    start = offsets[rows] + POINT.size
    end = offsets[rows + 1]
    while remaining.size:
        cur = start[remaining]
        if np.any(cur >= end[remaining]):
            raise ValueError("3D track does not contain its corresponding image row")
        remaining = remaining[packed[cur] != expected_tracks[remaining]]
        start[remaining] += 8
    return xyz[rows]
