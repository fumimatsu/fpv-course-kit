"""Local FPV course reconstruction CLI."""

import argparse
import csv
import json
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np

from layout import build, planes
from survey import measure, number, require, unit, vec


def path_csv(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        path = np.array(
            [
                [float(row[k]) for k in ("t", "x", "y", "z")]
                for row in csv.DictReader(stream)
            ]
        )
    require(
        len(path) >= 2 and np.isfinite(path).all() and (np.diff(path[:, 0]) > 0).all(),
        "need at least two finite t,x,y,z rows with increasing seconds",
    )
    return path


def audit(faces, boxes, path, expected, radius, max_gap):
    require(radius >= 0 and max_gap > 0, "bad radius or time gap")
    times = path[:, 0]
    pos = path[:, 1:]
    events, warnings = [], []
    for face in faces:
        d = pos - face["center"]
        depth = d @ face["normal"]
        # Only count a sign change. Runs on the plane are ambiguous for timing.
        idx = np.flatnonzero(abs(depth) > 1e-9)
        for left, right in zip(idx[:-1], idx[1:]):
            if depth[left] * depth[right] >= 0:
                continue
            if right - left > 1:
                xyz = d[left + 1]
                crossed_at = times[left + 1]
            else:
                alpha = -depth[left] / (depth[right] - depth[left])
                xyz = d[left] + alpha * (d[right] - d[left])
                crossed_at = times[left] + alpha * (times[right] - times[left])
            w, h = face["half"]
            margin = min(w - abs(xyz @ face["right"]), h - abs(xyz @ face["up"]))
            if margin < 0:
                continue
            if right - left > 2:
                warnings.append("on plane for multiple samples: " + face["id"])
            events.append(
                dict(
                    t=round(float(crossed_at), 6),
                    id=face["id"],
                    forward=bool(depth[right] > depth[left]),
                    margin_m=round(float(margin), 5),
                )
            )
    events.sort(key=lambda e: e["t"])
    if [e["id"] for e in events] != expected:
        warnings.append("crossing order or count")
    for e in events:
        if not e["forward"]:
            warnings.append("reverse: " + e["id"])
        if e["margin_m"] <= radius:
            warnings.append("low margin: " + e["id"])
    if (np.diff(times) > max_gap).any():
        warnings.append("trajectory gap")
    # Sweep segments through radius-expanded oriented boxes. Conservative at corners.
    for b in boxes:
        p = (pos - b["center"]) @ np.array(b["axes"]).T
        half = np.array(b["size"]) / 2 + radius
        delta = np.diff(p, axis=0)
        still = abs(delta) < 1e-12
        denom = np.where(still, 1, delta)
        lo, hi = (-half - p[:-1]) / denom, (half - p[:-1]) / denom
        enter = np.maximum(0, np.where(still, -np.inf, np.minimum(lo, hi)).max(axis=1))
        leave = np.minimum(1, np.where(still, np.inf, np.maximum(lo, hi)).min(axis=1))
        hit = np.flatnonzero(
            (enter <= leave) & ~(still & (abs(p[:-1]) > half)).any(axis=1)
        )
        if hit.size:
            i = hit[0]
            t = times[i] + enter[i] * (times[i + 1] - times[i])
            warnings.append(f"possible contact: {b['id']} at {t:.3f}s")
    return dict(
        status="review" if warnings else "pass",
        expected=expected,
        events=events,
        warnings=warnings,
        radius_m=radius,
        max_gap_s=max_gap,
    )


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)


def resolve(data, survey):
    """Turn four measured inside corners into a directed rectangular aperture."""
    data = deepcopy(data)
    for gate in data["gates"]:
        if "corners" not in gate:
            continue
        require(survey is not None, "corner IDs need --points")
        require(
            not any(k in gate for k in ("center", "opening", "up")), "ambiguous corners"
        )
        a, b, c, d = [vec(survey["points"][k]) for k in gate["corners"]]
        up = unit(c + d - a - b)
        across = unit(b + c - a - d)
        normal = unit(np.cross(across, up))
        dot = float(normal @ unit(vec(gate["normal"])))
        require(abs(dot) > 0.5, "direction hint too oblique: " + gate["id"])
        center = (a + b + c + d) / 4
        w, h = np.linalg.norm(b + c - a - d) / 2, np.linalg.norm(c + d - a - b) / 2
        right = np.cross(up, normal)
        fit = [
            center + i * right * w / 2 + j * up * h / 2
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        err = max(np.linalg.norm(x - y) for x, y in zip(fit, [a, b, c, d]))
        require(
            err <= 0.05 * min(w, h),
            f"check corners of {gate['id']}: {err:.3f} m misfit",
        )
        gate.update(
            center=center.tolist(),
            normal=(normal * np.sign(dot)).tolist(),
            up=up.tolist(),
            opening=[float(w), float(h)],
        )
    return data


def generate(data, path=None):
    track, names, boxes = build(data)
    faces = list(planes(track, names))
    entry = data.get("entry_count", 0)
    expected = data.get("expected", names + [names[entry]])
    require(
        isinstance(expected, list) and expected and all(n in names for n in expected),
        "expected must list known gate IDs",
    )
    report = dict(
        status="unverified", events=[], warnings=["no trajectory"], expected=expected
    )
    if path is not None:
        report = audit(
            faces,
            boxes,
            path,
            expected,
            number(data.get("radius_m", 0.15)),
            number(data.get("max_gap_s", 0.25)),
        )
    scene = dict(
        faces=faces,
        boxes=boxes,
        start=data["start"],
        report=report,
        path=[] if path is None else path.tolist(),
    )
    return track, scene


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["measure", "build"])
    parser.add_argument("project", type=Path)
    parser.add_argument(
        "--path", type=Path, help="metric flight CSV with t,x,y,z columns"
    )
    parser.add_argument(
        "--points", type=Path, help="aligned points.json for gate corners"
    )
    parser.add_argument("--out", type=Path, required=True, help="new directory")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.project.read_text(encoding="utf-8-sig"))
        if args.command == "measure":
            require(
                args.path is None and args.points is None,
                "--points and --path apply to build only",
            )
            files = {"points.json": encode(measure(data))}
            status = "measured"
        else:
            survey = (
                json.loads(args.points.read_text(encoding="utf-8-sig"))
                if args.points
                else None
            )
            data = resolve(data, survey)
            track, scene = generate(data, path_csv(args.path) if args.path else None)
            status = scene["report"]["status"]
            html = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
            files = {
                "layout.json": encode(track),
                "report.json": encode(scene["report"]),
                "index.html": html.replace(
                    "/*SCENE*/", encode(scene).replace("<", r"\u003c")
                ),
            }
        args.out.mkdir(parents=True, exist_ok=False)
        for name, content in files.items():
            (args.out / name).write_text(content + "\n", encoding="utf-8")
        print(status, args.out)
        return 2 if status == "review" else 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        np.linalg.LinAlgError,
        csv.Error,
    ) as e:
        print("error:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
