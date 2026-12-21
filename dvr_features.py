"""Read the VKMT v5 pair table and VKFT v6 keypoints from Spirula 2026.11.27.

Pair indices address the original .bin feature arrays, *not* the compacted
point2D indices of the COLMAP export. Image names are extensionless stems.
"""

from pathlib import Path
from struct import Struct

import numpy as np

_HEADER = Struct("<4sII")
_FEATURE = Struct("<4s6I")
_PAIR = Struct("<4I")
_U32 = Struct("<I")


def read_xy(feature_file):
    """Return float32 (x, y) pixels in descriptor order; skip descriptors and colors."""
    with Path(feature_file).open("rb") as f:
        header = f.read(_FEATURE.size)
        if len(header) != _FEATURE.size:
            raise ValueError(f"Truncated VKFT header in {feature_file}")
        magic, version, width, height, n, dim, _ = _FEATURE.unpack(header)
        if (magic, version) != (b"VKFT", 6) or not width or not height or dim != 128:
            raise ValueError(
                f"Expected Spirula VKFT v6 SIFT features in {feature_file}"
            )
        # x,y,scale,angle are interleaved; descriptors and colors come later.
        if n > (f.seek(0, 2) - _FEATURE.size) // 16:
            raise ValueError(f"Truncated keypoint table in {feature_file}")
        f.seek(_FEATURE.size)
        keypoints = f.read(n * 16)
    return np.frombuffer(keypoints, dtype="<f4").reshape(n, 4)[:, :2].copy()


def _table(path):
    raw = Path(path).read_bytes()
    if len(raw) < _HEADER.size:
        raise ValueError("Truncated VKMT header")
    magic, version, n = _HEADER.unpack_from(raw)
    if (magic, version) != (b"VKMT", 5):
        raise ValueError(
            f"Expected Spirula VKMT v5 in {path}, got {magic!r} v{version}"
        )
    pos = _HEADER.size
    if n > (len(raw) - pos) // 8:
        raise ValueError("Truncated VKMT image table")
    names = []
    counts = np.empty(n, dtype=np.uint32)
    for i in range(n):
        if pos + 4 > len(raw):
            raise ValueError("Truncated VKMT name length")
        (length,) = _U32.unpack_from(raw, pos)
        pos += 4
        end = pos + length
        if not length or end + 4 > len(raw):
            raise ValueError("Invalid VKMT image name")
        name = raw[pos:end].decode("utf-8").replace("\\", "/")
        if (
            ":" in name
            or "\0" in name
            or any(s in ("", ".", "..") for s in name.split("/"))
        ):
            raise ValueError(f"Unexpected VKMT image path {name!r}")
        names.append(name)
        (counts[i],) = _U32.unpack_from(raw, end)
        pos = end + 4
    if len(names) != len(set(names)) or pos + 4 > len(raw):
        raise ValueError("Invalid VKMT image table or missing pair count")
    (total,) = _U32.unpack_from(raw, pos)
    return names, counts, raw, pos + 4, total


def _pairs(raw, pos, total, counts, dvr=None):
    # VKMT stores camera models/assignments after the last pair. Those bytes
    # are deliberately excluded from the iterator by the declared pair count.
    size = len(raw)
    for _ in range(total):
        if pos + _PAIR.size > size:
            raise ValueError("Truncated VKMT pair header")
        i, j, model, n = _PAIR.unpack_from(raw, pos)
        pos += _PAIR.size
        end = pos + n * 8
        if i == j or max(i, j) >= len(counts) or end > size:
            raise ValueError("Invalid VKMT pair or truncated feature indices")
        if dvr is None or dvr[i] != dvr[j]:
            m = np.frombuffer(raw, dtype="<u4", count=n * 2, offset=pos).reshape(n, 2)
            if n and (m[:, 0].max() >= counts[i] or m[:, 1].max() >= counts[j]):
                raise ValueError(f"VKMT feature index out of bounds for pair {i}, {j}")
            yield i, j, model, m
        pos = end


def read_matches(path):
    """Return (names, feature_counts, iterator of (i, j, model, uint32[n, 2])).

    Names and feature indices use zero-based indexing. Column 0 addresses
    image i and column 1 image j. Match arrays are views of the same bytes.
    """
    names, counts, raw, pos, total = _table(path)
    return names, counts, _pairs(raw, pos, total, counts)
