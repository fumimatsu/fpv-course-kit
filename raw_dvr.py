"""Review-only HDZero Nano 90 localization against a dual-fisheye Spirula survey."""

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

try:
    import cv2
    import scipy  # noqa: F401 - optional dependency check
except ImportError as exc:
    if __name__ == "__main__":
        sys.exit(
            "Missing optional dependencies for raw DVR localization ('opencv-python-headless' and 'scipy').\n"
            "Install them with:\n"
            "  python -m pip install -r requirements-dvr.txt"
        )
    raise exc

import pipeline
from dvr_constraints import InsufficientCoverage, solve
from dvr_map import build
from dvr_motion import motion_edges
from dvr_pose import correspondences, locate
from survey import friendly_error

CAL = dict(fx=385.94, fy=387.65, cx=480.0, cy=360.0, k=[0.1451, -0.073, 0.0102, 0.002])


def sample(video, out, start, end, mask):
    if not (0 <= start < end and np.isfinite(end)):
        raise ValueError("Check video interval")
    folder = out / "images/dvr"
    folder.mkdir(parents=True)
    masks = out / "masks/dvr"
    image = cv2.imread(str(mask), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape != (720, 960) or not image.any():
        raise ValueError("Provide a 960x720 visibility mask")
    blob = cv2.imencode(".png", image)[1].tobytes()
    masks.mkdir(parents=True)
    v = cv2.VideoCapture(str(video))
    stamps = []
    previous = -1
    tick = int(np.ceil(start * 30))
    try:
        while tick / 30 < end and v.grab():
            t = v.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if (
                not np.isfinite(t)
                or t <= previous
                or (previous >= 0 and t - previous > 0.10)
            ):
                raise ValueError("Non-monotonic video timestamps")
            previous = t
            if t + 0.0001 < tick / 30:
                continue
            ok, img = v.retrieve()
            if not ok or img.shape[:2] != (720, 1280):
                raise ValueError("Expected pillarboxed 1280x720 Nano 90 video")
            ms = round(t * 1000)
            stem = f"f{len(stamps):05d}_t{ms:06d}"
            if not cv2.imwrite(
                str(folder / (stem + ".jpg")),
                img[:, 160:1120],
                [cv2.IMWRITE_JPEG_QUALITY, 94],
            ):
                raise IOError("JPEG write failed")
            (masks / (stem + ".png")).write_bytes(blob)
            stamps.append(ms)
            tick += 1
    finally:
        v.release()
    if (
        len(stamps) < 30
        or np.any(np.diff(stamps) <= 0)
        or end - stamps[-1] / 1000 > 0.1
    ):
        raise ValueError("Short or incomplete video interval")
    return stamps


def prepare(root, video, out, step, scale, start, end, mask):
    exe = pipeline.executable(None)
    if not exe:
        raise ValueError("Install Spirula first")
    out.mkdir(parents=True)
    data = build(root, step, scale)
    if {s.split("/")[0] for s in data["name"]} != {"cam0", "cam1"}:
        raise ValueError("Expected dual-fisheye cam0 and cam1 folders")
    np.savez(out / "map.npz", **data)
    stamps = sample(video, out, start, end, mask)
    pipeline.execute(
        out,
        "extract",
        str(exe),
        "sfm",
        "extract",
        out / "images",
        "-o",
        out / "features",
        "--quiet",
        "--masks",
        out / "masks",
    )
    for n in data["name"]:
        dst = out / "features" / (n + ".bin")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / "features" / (n + ".bin"), dst)
    pipeline.execute(
        out,
        "match",
        str(exe),
        "sfm",
        "match",
        out / "features",
        "-o",
        out / "matches.bin",
        "--pairs",
        "prefilter",
        "--sequence",
        "dvr",
        "--sequence",
        "cam0,cam1",
        "--overlap",
        "15",
        "--camera-model",
        "opencv-fisheye",
        "--focal",
        "dvr=385.6",
        "--distortion",
        "dvr=0.1448,-0.0684,0.0055,0.0036",
        "--quiet",
    )
    return stamps


def quality(ms, pos, w, e):
    if (
        len(ms) < 30
        or not np.all(np.diff(ms) > 0)
        or not np.isfinite(pos).all()
        or not np.isfinite(w).all()
        or not np.isfinite(e).all()
    ):
        raise InsufficientCoverage("Invalid pose series")
    anchor = (w > 0.5) & (e < 2)
    valid = ms[anchor]
    gaps = np.diff(np.r_[ms[0], valid, ms[-1]])
    if len(valid) < 0.30 * len(ms) or gaps.max() > 3500:
        raise InsufficientCoverage("Insufficient fixed-map support")
    # Suppress unsupported intervals. Never count the fitted curve through a long gap.
    keep = anchor.copy()
    idx = np.flatnonzero(anchor)
    for i, j in zip(idx, idx[1:]):
        if ms[j] - ms[i] <= 500:
            keep[i:j] = True
    # Fits adjacent to a long unsupported segment can drift before the gap.
    for i, j in zip(idx, idx[1:]):
        if ms[j] - ms[i] > 500:
            keep[(ms >= ms[i] - 350) & (ms <= ms[j] + 350)] = False
    keep[(ms < valid[0] + 350) | (ms > valid[-1] - 350)] = False
    if keep.sum() < max(15, 0.5 * len(ms)):
        raise InsufficientCoverage("Too few positions after excluding weak intervals")
    segments = np.split(
        ms[~keep], np.flatnonzero(np.diff(np.flatnonzero(~keep)) > 1) + 1
    )
    return keep, dict(
        status="review_required",
        samples=len(ms),
        anchors=len(valid),
        retained=int(keep.sum()),
        longest_anchor_gap_s=float(gaps.max()) / 1000,
        omitted_s=[
            [float(v[0]) / 1000, float(v[-1]) / 1000] for v in segments if len(v)
        ],
    )


def estimate(out, map_path, stamps, uptilt, ground, workers):
    if not np.isfinite(ground) or not 0 <= uptilt <= 90:
        raise ValueError("Invalid ground or camera angle")
    ts, obs = correspondences(out, map_path)
    if not np.array_equal(ts, stamps):
        raise ValueError("DVR timestamp mismatch")
    poses = locate(ts, obs, CAL)
    if len(poses) < max(20, 0.35 * len(ts)):
        raise InsufficientCoverage("Too few fixed poses")
    edges = motion_edges(out, CAL, workers=workers)
    if not np.array_equal(edges[0], ts) or len(edges[1]) < 0.5 * len(ts):
        raise InsufficientCoverage("Too few motion constraints")
    ms, pos, R, w, e = solve(poses, edges, uptilt)
    keep, report = quality(ms, pos, w, e)
    report.update(pnp=len(poses), camera_tilt_deg=uptilt, ground_m=ground)
    rows = np.column_stack((ms / 1000, -pos[:, 0], pos[:, 2] - ground, pos[:, 1]))
    return rows[keep], report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("survey", type=Path)
    p.add_argument("video", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--mask", required=True, type=Path)
    p.add_argument("--start", type=float, required=True)
    p.add_argument("--end", type=float, required=True)
    p.add_argument("--frame-step", type=int, default=1)
    p.add_argument("--meters-per-unit", required=True, type=float)
    p.add_argument("--ground", type=float, default=0)
    p.add_argument("--uptilt", type=float, required=True)
    p.add_argument("--workers", type=int, default=1, choices=range(1, 5))
    a = p.parse_args()
    if not np.isfinite(a.ground) or not 0 <= a.uptilt <= 90:
        p.error("Invalid ground or angle")
    stamps = prepare(
        a.survey,
        a.video,
        a.out,
        a.frame_step,
        a.meters_per_unit,
        a.start,
        a.end,
        a.mask,
    )
    rows, report = estimate(
        a.out, a.out / "map.npz", stamps, a.uptilt, a.ground, a.workers
    )
    report.update(meters_per_unit=a.meters_per_unit, frame_step=a.frame_step)
    (a.out / "quality.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    np.savetxt(
        a.out / "flight.csv",
        rows,
        delimiter=",",
        header="t,x,y,z",
        comments="",
        fmt="%.7f",
    )
    print(json.dumps(report))


if __name__ == "__main__":
    try:
        main()
    except (InsufficientCoverage, ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"error": friendly_error(exc)}), file=sys.stderr)
        sys.exit(1)
