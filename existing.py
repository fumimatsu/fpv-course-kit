"""Inspect a pre-trained PLY locally. No trainer or source video required."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from plan import FRAMES, aligned, vertices
from survey import friendly_error, require


def projection(p, dest):
    lo, hi = np.percentile(p, [0.5, 99.5], axis=0)
    require(np.isfinite([lo, hi]).all() and np.max(hi - lo) > 0, "No spatial extent")
    step = np.max(hi - lo) / 1399
    shape = np.maximum(64, np.ceil((hi - lo) / step).astype(int) + 1)
    left, top = (lo + hi) / 2 + [-step * (shape[0] - 1) / 2, step * (shape[1] - 1) / 2]
    xy = np.rint((p - [left, top]) / [step, -step])
    x, y = xy[((xy >= 0) & (xy < shape)).all(1)].astype(int).T
    w, h = map(int, shape)
    counts = np.bincount(y * w + x, minlength=w * h).reshape(h, w)
    bright = np.log1p(counts)
    require(bright.any(), "No points in preview")
    k = np.clip(bright / np.percentile(bright[bright > 0], 99.7), 0, 1)
    rgb = (
        np.array([9, 20, 32])
        + np.sqrt(k[:, :, None]) * [91, 195, 191]
        + (k[:, :, None] ** 3) * [150, 35, 25]
    )
    Image.fromarray(rgb.astype("uint8")).save(dest)
    return dict(left=left, top=top, step=step, file=dest.name)


def inspect(path, out):
    require(
        path.suffix.lower() == ".ply",
        "Export a standard uncompressed binary little-endian PLY with XYZ first.",
    )
    v = vertices(path)
    names = set(v.dtype.names)
    require("packed_position" not in names, "Unpack compressed PLY first")
    stride = max(1, (len(v) + 1999999) // 2000000)
    p = v[::stride]
    xyz = aligned(p)
    ok = np.isfinite(xyz).all(1)
    if "opacity" in names:
        ok &= p["opacity"] >= -3
    require(ok.any(), "No finite visible points")
    meta = dict(
        vertices=len(v),
        stride=stride,
        preview_points=int(ok.sum()),
        gaussian_fields={
            "opacity",
            "scale_0",
            "scale_1",
            "scale_2",
            "rot_0",
            "rot_1",
            "rot_2",
            "rot_3",
        }
        <= names,
        views={},
    )
    out.mkdir(parents=True, exist_ok=False)
    xyz = xyz[ok]
    for frame in FRAMES:
        order, sign = FRAMES[frame]
        q = xyz[:, order] * sign
        meta["views"][frame] = [
            projection(q[:, axes], out / f"{frame}-{tag}.png")
            for tag, axes in [("plan", [0, 2]), ("side", [0, 1])]
        ]
    data = json.dumps(meta, indent=2, allow_nan=False)
    (out / "model.json").write_text(data, encoding="utf8")
    page = Path(__file__).with_name("existing.html").read_text(encoding="utf8")
    (out / "index.html").write_text(page.replace("MODEL_DATA", data), encoding="utf8")
    return meta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ply", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    a = cli.parse_args()
    try:
        result = inspect(a.ply, a.out)
        print(result["vertices"], "vertices", a.out / "index.html")
    except (OSError, ValueError, IndexError, OverflowError) as exc:
        sys.exit(friendly_error(exc))
