"""Convert registered COLMAP camera centres to metric, time-stamped Kit paths."""

import argparse
import csv
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np

from survey import friendly_error, number, require


def records(path):
    with path.open("rb") as f:
        size = path.stat().st_size
        (count,) = struct.unpack("<Q", f.read(8))
        for _ in range(count):
            _, w, x, y, z, tx, ty, tz, _ = struct.unpack("<i7di", f.read(64))
            name = bytearray()
            while True:
                ch = f.read(1)
                require(ch and len(name) < 4096, "Invalid image name")
                if ch == b"\0":
                    break
                name.extend(ch)
            (observations,) = struct.unpack("<Q", f.read(8))
            f.seek(24 * observations, 1)
            require(f.tell() <= size, "Truncated observations")
            require(
                abs(w * w + x * x + y * y + z * z - 1) < 1e-4, "Invalid pose quaternion"
            )
            v = np.array([x, y, z])
            t = np.array([tx, ty, tz])
            # COLMAP stores a world-to-camera rotation and translation.
            center = -(t + 2 * np.cross(v, np.cross(v, t) - w * t))
            yield name.decode().replace("\\", "/"), center
        require(f.tell() == size, "Unexpected data after camera records")


def extract(path, prefix, transform, fps=None, offset=0.0):
    prefix = prefix.replace("\\", "/").strip("/")
    require(prefix and np.isfinite(offset), "Specify a folder prefix and finite offset")
    m = np.asarray(transform, dtype=float)
    require(
        m.shape == (4, 4) and np.isfinite(m).all() and np.allclose(m[3], [0, 0, 0, 1]),
        "Invalid 4x4 transform",
    )
    a = m[:3, :3]
    require(
        np.linalg.det(a) > 0
        and np.allclose(
            a.T @ a, np.eye(3) * np.linalg.norm(a[:, 0]) ** 2, atol=1e-10, rtol=1e-5
        ),
        "Expected a proper similarity",
    )
    if fps is not None:
        require(np.isfinite(fps) and fps > 0, "Invalid frame rate")
    rows = []
    for name, c in records(path):
        if not name.startswith(prefix + "/"):
            continue
        stem = Path(name).stem
        timestamp = re.fullmatch(r"f\d+_t(\d+)", stem)
        if timestamp:
            t = int(timestamp[1]) / 1000
        else:
            require(
                stem.isdigit() and fps is not None,
                "Use frame numbers with --fps or fNNN_tMILLISECONDS names",
            )
            t = int(stem) / fps
        point = a @ c + m[:3, 3]
        require(
            np.isfinite(point).all() and np.isfinite(t + offset),
            "Invalid position or time",
        )
        rows.append((t + offset, *point))
    rows.sort()
    require(
        len(rows) > 1 and all(b[0] > a[0] for a, b in zip(rows, rows[1:])),
        "Insufficient poses or duplicate timestamps",
    )
    return rows


def same_scene(meta):
    require(
        meta["frame"] == "spirula", "Only use --same-scene with a Kit Spirula export"
    )
    s = number(meta["meters_per_unit"])
    require(s > 0, "Invalid scale")
    return [
        [-s, 0, 0, 0],
        [0, 0, s, -number(meta["ground"])],
        [0, s, 0, 0],
        [0, 0, 0, 1],
    ]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("images", type=Path)
    cli.add_argument("--prefix", required=True)
    cli.add_argument("--fps", type=float)
    cli.add_argument("--offset", type=float, default=0)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--same-scene",
        type=Path,
        help="candidates.json for the same uncentred Spirula workspace",
    )
    mode.add_argument(
        "--transform", type=Path, help="JSON 4x4 camera-world to Kit similarity"
    )
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    m = json.loads((args.transform or args.same_scene).read_text(encoding="utf-8-sig"))
    rows = extract(
        args.images,
        args.prefix,
        same_scene(m) if args.same_scene else m,
        args.fps,
        args.offset,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "x", "y", "z"])
        w.writerows(rows)
    print(json.dumps(dict(poses=len(rows), start=rows[0][0], end=rows[-1][0])))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, struct.error, OSError) as e:
        print(json.dumps({"error": friendly_error(e)}), file=sys.stderr)
        sys.exit(1)
