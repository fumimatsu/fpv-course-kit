"""Make a local, clickable top view of a Y-up, little-endian float PLY."""

import argparse
import base64
import json
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from survey import friendly_error, require

TYPES = dict(
    float="f4", float32="f4", double="f8", float64="f8", uchar="u1", uint8="u1"
)


def vertices(path):
    with path.open("rb") as f:
        require(
            f.readline(64).strip() == b"ply"
            and f.readline(128).strip() == b"format binary_little_endian 1.0",
            "export standard binary little endian PLY first",
        )
        fields, count, collecting = [], None, False
        for _ in range(1024):
            line = f.readline(4096).decode("ascii").split()
            require(line, "invalid PLY header")
            if line[0] == "end_header":
                break
            if line[0] == "element":
                collecting = count is None
                if collecting:
                    require(line[1] == "vertex", "first element must be vertex")
                    count = int(line[2])
            elif line[0] == "property" and collecting:
                require(
                    len(line) == 3 and line[1] in TYPES, "unsupported vertex property"
                )
                fields.append((line[2], "<" + TYPES[line[1]]))
        else:
            raise ValueError("header too long")
        dtype = np.dtype(fields)
        require(
            count and count > 0 and {"x", "y", "z"}.issubset(dtype.names or ()),
            "need XYZ vertices",
        )
        require(
            path.stat().st_size >= f.tell() + count * dtype.itemsize,
            "truncated vertex data",
        )
        return np.memmap(path, dtype=dtype, mode="r", offset=f.tell(), shape=(count,))


FRAMES = {
    "y-up": ((0, 1, 2), (1, 1, 1)),
    "spirula": ((0, 1, 2), (1, -1, -1)),
    "z-up": ((0, 2, 1), (1, 1, -1)),
}


def load_calibration(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    require(isinstance(data, dict), "calibration file must be a JSON object")
    frame = data.get("frame")
    scale = float(data["meters_per_unit"])
    ground = float(data.get("ground", 0.0))
    require(
        frame in FRAMES and np.isfinite([scale, ground]).all() and scale > 0,
        "invalid calibration file (expected frame, positive meters_per_unit, finite ground)",
    )
    return frame, scale, ground


def aligned(v, frame="y-up", scale=1.0, ground=0.0):
    require(
        frame in FRAMES and np.isfinite([scale, ground]).all() and scale > 0,
        "invalid coordinate transform",
    )
    order, sign = FRAMES[frame]
    p = np.column_stack([v["xyz"[i]] for i in order]).astype(float)
    p *= np.asarray(sign) * scale
    p[:, 1] -= ground
    return p


def render(path, bounds, pixels, frame="y-up", meters=1.0, ground=0.0):
    x0, x1, y0, y1, z0, z1 = bounds
    require(
        np.isfinite(bounds).all() and x0 < x1 and y0 < y1 and z0 < z1, "invalid bounds"
    )
    require(128 <= pixels <= 4096, "pixels must be 128 to 4096")
    pts = vertices(path)
    scale = (pixels - 1) / max(x1 - x0, z1 - z0)
    width, height = [1 + round(span * scale) for span in (x1 - x0, z1 - z0)]
    require(min(width, height) > 1, "area too narrow")
    rgb = np.zeros((height * width, 3), dtype=np.uint8)
    peak = np.full(height * width, -np.inf)
    names = set(pts.dtype.names)
    for offset in range(0, len(pts), 250000):
        p = pts[offset : offset + 250000]
        x, y, z = aligned(p, frame, meters, ground).T
        keep = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1) & (z >= z0) & (z <= z1)
        if "opacity" in names:
            keep &= p["opacity"] >= -3
        p = p[keep]
        if not len(p):
            continue
        x, y, z = x[keep], y[keep], z[keep]
        col = np.rint((x - x0) * scale).astype(int)
        row = np.rint((z1 - z) * scale).astype(int)
        idx = row * width + col
        np.maximum.at(peak, idx, y)
        top = y == peak[idx]
        p = p[top]
        if {"f_dc_0", "f_dc_1", "f_dc_2"} <= names:
            color = (
                0.5
                + 0.28209479 * np.column_stack([p["f_dc_" + str(i)] for i in range(3)])
            ) * 255
        elif {"red", "green", "blue"} <= names:
            color = np.column_stack([p[k] for k in ("red", "green", "blue")])
        else:
            color = np.array([65, 200, 225]) * (
                0.35 + 0.65 * (y[top, None] - y0) / (y1 - y0)
            )
        rgb[idx[top]] = np.clip(color, 0, 255)
    require(np.isfinite(peak).any(), "no visible points in bounds")
    buf = BytesIO()
    Image.fromarray(rgb.reshape(height, width, 3)).save(buf, format="PNG")
    return buf.getvalue(), dict(
        left=x0, top=z1, pixels_per_unit=scale, width=width, height=height
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ply", type=Path)
    cli.add_argument(
        "--bounds",
        type=float,
        nargs=6,
        required=True,
        metavar=("xmin", "xmax", "ymin", "ymax", "zmin", "zmax"),
    )
    cli.add_argument("--pixels", type=int, default=1600)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument(
        "--calibration",
        type=Path,
        help="calibration.json exported by existing.py survey page",
    )
    cli.add_argument("--frame", choices=FRAMES)
    cli.add_argument("--meters-per-unit", type=float)
    cli.add_argument("--ground", type=float)
    a = cli.parse_args()
    try:
        frame, scale, ground = (
            load_calibration(a.calibration) if a.calibration else ("y-up", 1.0, 0.0)
        )
        if a.frame is not None:
            frame = a.frame
        if a.meters_per_unit is not None:
            scale = a.meters_per_unit
        if a.ground is not None:
            ground = a.ground
        png, m = render(a.ply, a.bounds, a.pixels, frame, scale, ground)
        m.update(frame=frame, meters_per_unit=scale, ground=ground)
        meta = json.dumps(m)
        a.out.mkdir(exist_ok=False, parents=True)
        (a.out / "plan.png").write_bytes(png)
        (a.out / "map.json").write_text(meta, encoding="utf-8")
        page = """<!doctype html><meta charset="utf-8"><title>Survey · XZ</title>
<style>body{background:#101b29;color:white;font:16px system-ui}img{display:block;max-width:100%;cursor:crosshair}
header{position:sticky;top:0;padding:12px;background:#18314a}output{color:#76eada}</style>
<header>+Z ↑ &nbsp; +X → &nbsp; Click to record X, Z in plan coordinates &nbsp; <output></output></header>
<img alt="Top view" src="data:image/png;base64,PNGDATA"><pre></pre>
<script>const m=MAPDATA,img=document.querySelector('img'),out=document.querySelector('output');
function point(e){let b=img.getBoundingClientRect(),u=(e.clientX-b.x)*m.width/b.width-.5,v=(e.clientY-b.y)*m.height/b.height-.5;
return [m.left+u/m.pixels_per_unit,m.top-v/m.pixels_per_unit].map(n=>n.toFixed(3)).join(', ')}
img.onpointermove=e=>out.textContent=point(e);
img.onclick=e=>document.querySelector('pre').textContent+=point(e)+'\\n';</script>"""
        (a.out / "index.html").write_text(
            page.replace("MAPDATA", meta).replace(
                "PNGDATA", base64.b64encode(png).decode()
            ),
            encoding="utf-8",
        )
        print(meta)
    except (ValueError, KeyError, TypeError, OSError, IndexError, OverflowError) as e:
        sys.exit(friendly_error(e))


if __name__ == "__main__":
    main()
