"""Propose upright and optional horizontal frames, never order or clearance."""

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

try:
    from scipy.spatial import cKDTree
except ImportError as exc:
    if __name__ == "__main__":
        sys.exit(
            "Missing optional dependency 'scipy'. "
            "Install gate detection requirements with:\n"
            "  python -m pip install -r requirements-gates.txt"
        )
    raise exc

from plan import FRAMES, aligned, load_calibration, vertices
from survey import friendly_error, require


def cloud(path, frame, scale, ground, ceiling, max_sigma=0.30):
    v = vertices(path)
    p = aligned(v, frame, scale, ground)
    ok = np.isfinite(p).all(1) & (p[:, 1] >= 0.25) & (p[:, 1] <= ceiling)
    if "opacity" in v.dtype.names:
        ok &= v["opacity"] > np.log(0.1 / 0.9)
    if all("scale_" + str(i) in v.dtype.names for i in range(3)):
        for i in range(3):
            ok &= v["scale_" + str(i)] < np.log(max_sigma / scale)
    p = p[ok]
    require(len(p) > 0, "No usable points. Check up axis, scale, ground and height.")
    return p[np.unique(np.floor(p / 0.10), axis=0, return_index=True)[1]]


def peaks(p):
    # Sparse horizontal cells, one vote per occupied height slice.
    cells = np.floor(p[:, [0, 2]] / 0.12)
    bins = np.unique(np.column_stack((cells, np.floor(p[:, 1] / 0.2))), axis=0)
    keys, counts = np.unique(bins[:, :2], axis=0, return_counts=True)
    xy = (keys + 0.5) * 0.12
    tree = cKDTree(xy)
    votes = np.array([counts[ids].sum() for ids in tree.query_ball_point(xy, 0.24)])
    selected = []
    used = set()
    for i in np.argsort(-votes):
        if votes[i] < 9:
            break
        if i in used:
            continue
        selected.append(xy[i])
        used.update(tree.query_ball_point(xy[i], 0.45))
    return selected


def empty_diagnostics(axes, pairs, candidates, span, height, tol, min_score):
    """Explain the last completed filter. Spacing is a clue, never a calibration."""
    count = axes.n
    spacing = None
    if count >= 2:
        distances = axes.query(axes.data, k=2)[0][:, 1]
        spacing = round(float(np.median(distances)), 3)
    best = max((c["score"] for c in candidates), default=None)
    if count < 2:
        reason = "insufficient_posts"
        ja = "支柱候補が2本未満です。地面と支柱の撮影範囲を確認してください。"
        en = "Fewer than two posts. Check ground level and capture coverage."
    elif not pairs:
        reason = "span_mismatch"
        ja = f"指定幅に合う組がありません（許容差 ±{tol:g} m）。"
        en = f"No pairs match the requested span within ±{tol:g} m."
    elif not candidates:
        reason = "frame_geometry"
        ja = "横棒や支柱の欠損、開口部の遮蔽を調べてください。"
        en = "Check for missing rails or posts and blocked openings."
    else:
        reason = "below_min_score"
        ja = f"最高スコア {best:.4g}。--min-score {min_score:g} を下げて弱い候補を目視確認してください。"
        en = f"Best score {best:.4g}. Lower --min-score {min_score:g} to inspect weaker proposals."
    if spacing is not None:
        ja += f" 最近傍の支柱間隔の中央値は約 {spacing:g} m（参考値）。"
        en += f" Median nearest post spacing is about {spacing:g} m (reference only)."
    ja += (
        f" 縮尺（--meters-per-unit）、--span {span:g} m、--height {height:g} m と"
        "上方向（--frame）を確認してください。"
    )
    en += (
        f" Check scale (--meters-per-unit), --span {span:g} m, --height {height:g} m "
        "and up axis (--frame)."
    )
    return {
        "reason": reason,
        "post_count": count,
        "matching_pairs": pairs,
        "median_nearest_post_m": spacing,
        "best_score": best,
        "hint_ja": ja,
        "hint_en": en,
    }


def detect(p, span, height, tol, min_score=21, *, diagnostics=None):
    if diagnostics is not None:
        diagnostics.clear()
    xz = p[:, [0, 2]]
    tree = cKDTree(xz)
    posts = []
    for seed in peaks(p):
        for radius in (0.34, 0.235, 0.235):
            ids = tree.query_ball_point(seed, radius)
            if not ids:
                break
            seed = np.median(xz[ids], axis=0)
        if not ids:
            continue
        h = p[ids, 1]
        if len(np.unique(np.floor(h / 0.2))) < 6 or np.ptp(h) < height * 0.45:
            continue
        posts.append((seed, h))
    axes = cKDTree(np.asarray([x for x, h in posts]).reshape(-1, 2))
    pairs = 0
    candidates = []
    # Horizontal crossbar plus two supported sides and a largely empty interior.
    for i, j in sorted(axes.query_pairs(span + tol)):
        a, ha = posts[i]
        b, hb = posts[j]
        width = np.linalg.norm(b - a)
        if width < max(0.1, span - tol):
            continue
        pairs += 1
        u = (b - a) / width
        n = np.array([-u[1], u[0]])
        c = (a + b) * 0.5
        ids = tree.query_ball_point(c, width * 0.52)
        q = xz[ids] - c
        side = q @ u
        keep = (np.abs(q @ n) < 0.24) & (np.abs(side) < width * 0.36)
        y = p[ids, 1][keep]
        side = side[keep]
        if len(y) < 6:
            continue
        rail = np.floor((side / width + 0.36) * 10)
        heights = np.unique(np.round(y * 10) / 10)
        top = []
        for h in heights:
            if h < height * 0.85:
                continue
            mask = np.abs(y - h) < 0.18
            score = len(np.unique(rail[mask]))
            if score >= 6:
                top.append((score, int(mask.sum()), h))
        taken = []
        for cross, _, y0 in sorted(top, reverse=True):
            if any(abs(t - y0) < height * 0.48 for t in taken):
                continue
            top_y = float(np.median(y[np.abs(y - y0) < 0.22]))
            mid = top_y - height / 2
            if mid < 0.3:
                continue

            def side_score(h):
                bins = np.floor(((h - mid) / height + 0.40) * 10)
                return len(np.unique(bins[(bins >= 0) & (bins < 8)]))

            left, right = side_score(ha), side_score(hb)
            if min(left, right) < 6:
                continue
            inner = np.abs(y - mid) < height * 0.31
            occupied = len(
                np.unique(
                    np.column_stack(
                        (rail[inner], np.floor((y[inner] - mid) / height * 8))
                    ),
                    axis=0,
                )
            )
            if occupied > 12:
                continue
            taken.append(top_y)
            candidates.append(
                dict(
                    center=[c[0], mid, c[1]],
                    normal_axis=[n[0], 0.0, n[1]],
                    post_span_m=width,
                    top_y_m=top_y,
                    support=[left, right, cross],
                    interior_cells=occupied,
                    score=float(
                        left + right + cross - occupied * 0.4 - abs(width - span) / tol
                    ),
                )
            )
    keep = []
    for item in sorted(candidates, key=lambda v: -v["score"]):
        if item["score"] < min_score:
            continue
        if any(
            np.linalg.norm(np.subtract(item["center"], k["center"])) < 0.50
            and abs(np.dot(item["normal_axis"], k["normal_axis"])) > 0.87
            for k in keep
        ):
            continue
        item["id"] = f"C{len(keep) + 1:03}"
        keep.append(item)
    if diagnostics is not None and not keep:
        diagnostics.update(
            empty_diagnostics(axes, pairs, candidates, span, height, tol, min_score)
        )
    return keep


def horizontal(p, items, span, min_score=21):
    """Seed squares on either side of a measured crossbar. Require four rails."""
    tree = cKDTree(p)
    candidates = []
    for g in items:
        u = np.array(g["normal_axis"])
        r = np.cross([0, 1, 0], u)
        bar = np.array(g["center"])
        bar[1] = g["top_y_m"]
        for sign in (-1, 1):
            c = bar + sign * span / 2 * u
            local = p[tree.query_ball_point(c, span * 0.8)] - c
            q = local[np.abs(local[:, 1]) < 0.21] @ np.stack((u, r)).T
            inner = q[(np.abs(q) < span * 0.31).all(axis=1)]
            occupied = len(np.unique(np.floor(inner / span * 8), axis=0))
            if occupied > 8:
                continue
            support = []
            for x, y in (q.T, q.T[::-1]):
                for side in (-1, 1):
                    edge = y[
                        (np.abs(x - side * span / 2) < 0.24) & (abs(y) < span * 0.36)
                    ]
                    support.append(len(np.unique(np.floor((edge / span + 0.36) * 10))))
            score = sum(support) * 0.75 - occupied * 0.4
            if min(support) >= 5 and score >= min_score:
                candidates.append(
                    dict(
                        center=c.tolist(),
                        normal_axis=[0, 1, 0],
                        up=u.tolist(),
                        post_span_m=span,
                        height_m=span,
                        support=support,
                        interior_cells=occupied,
                        score=score,
                    )
                )
    keep = []
    for g in sorted(candidates, key=lambda v: -v["score"]):
        if any(
            np.linalg.norm(np.subtract(g["center"], k["center"])) < 0.50 for k in keep
        ):
            continue
        g["id"] = f"H{len(keep) + 1:03}"
        keep.append(g)
    return keep


def overlay(p, items, path):
    # North-up XZ review. Vertical levels share one marker location.
    img = Image.new("RGB", (1400, 1200), "#0e1a26")
    draw = ImageDraw.Draw(img)
    xz = p[:, [0, 2]]
    lo, hi = np.percentile(xz, [1, 99], axis=0)
    if items:
        centers = np.array([g["center"][::2] for g in items])
        lo = np.minimum(lo, centers.min(0))
        hi = np.maximum(hi, centers.max(0))
    s = min([1300, 1070] / np.maximum(hi - lo, 0.1))

    def pixel(x):
        return np.rint((np.asarray(x) - (hi + lo) * 0.5) * [s, -s] + [700, 620]).astype(
            int
        )

    draw.point(list(map(tuple, pixel(xz))), fill="#40536a")
    draw.rectangle((0, 0, 1400, 38), fill="#0e1a26")
    draw.text(
        (14, 10),
        f"XZ    +Z up    |    {len(items)} candidates    |    review direction and clear opening",
        fill="white",
        font_size=17,
    )
    labels = {}
    for g in items:
        c = np.array(g["center"][::2])
        n = g["normal_axis"]
        d = np.array([n[2], -n[0]]) * 0.5 * g["post_span_m"]
        if "up" in g:
            a = np.array(g["up"][::2]) * g["height_m"] / 2
            b = np.array([-a[1], a[0]])
            draw.polygon(
                [
                    tuple(pixel(c + i * a + j * b))
                    for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))
                ],
                outline="#ffb845",
                width=3,
            )
        else:
            draw.line(
                [tuple(pixel(c - d)), tuple(pixel(c + d))], fill="#63efcc", width=4
            )
        x, z = pixel(c)
        key = (round(x / 40), round(z / 30))
        line = labels.get(key, 0)
        draw.text(
            (x + 3, z + line * 14),
            g["id"],
            font_size=13,
            fill="white",
            stroke_width=2,
            stroke_fill="#0e1a26",
        )
        labels[key] = line + 1
    img.save(path)
    return pixel


def review(out, p, items, pixel, meta):
    tree = cKDTree(p[:, [0, 2]])
    views = []
    for item in items:
        c = np.array(item["center"])
        n = np.array(item["normal_axis"])
        w = item["post_span_m"]
        h = item.get("height_m", meta["height"])
        ids = tree.query_ball_point(c[::2], w * 0.8 + 0.5)
        up = item.get("up", [0, 1, 0])
        local = (p[ids] - c) @ np.array([np.cross(up, n), up, n]).T
        xy = local[(np.abs(local[:, 2]) < 0.35) & (np.abs(local[:, 1]) < h * 0.8), :2]
        views.append(
            dict(
                uv=pixel(c[::2]).tolist(),
                section=np.rint(xy * 100).astype(int).tolist(),
            )
        )
    template = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    content = template.replace(
        "/*MODEL*/null", json.dumps(dict(meta=meta, views=views), allow_nan=False)
    ).replace(
        "MAP_BASE64", base64.b64encode((out / "candidates.png").read_bytes()).decode()
    )
    (out / "index.html").write_text(content, encoding="utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ply", type=Path)
    cli.add_argument(
        "--calibration",
        type=Path,
        help="calibration.json exported by existing.py survey page",
    )
    cli.add_argument("--frame", choices=FRAMES)
    cli.add_argument("--meters-per-unit", type=float)
    cli.add_argument(
        "--ground",
        type=float,
        help="Ground elevation in metres after frame conversion",
    )
    cli.add_argument("--ceiling", type=float, default=12)
    cli.add_argument(
        "--span",
        type=float,
        required=True,
        help="Approximate distance between post centres in metres",
    )
    cli.add_argument(
        "--height",
        type=float,
        required=True,
        help="Approximate top to bottom rail spacing in metres",
    )
    cli.add_argument(
        "--horizontal",
        action="store_true",
        help="Also search for horizontal squares of side --span atop upright frames",
    )
    cli.add_argument("--tolerance", type=float, default=0.45)
    cli.add_argument(
        "--min-score",
        type=float,
        default=21,
        help="Minimum geometric support, 0..24 (not probability)",
    )
    cli.add_argument("--out", type=Path, required=True)
    a = cli.parse_args()
    if a.calibration:
        frame, scale, ground = load_calibration(a.calibration)
        if a.frame is not None:
            frame = a.frame
        if a.meters_per_unit is not None:
            scale = a.meters_per_unit
        if a.ground is not None:
            ground = a.ground
    else:
        require(
            a.frame is not None and a.meters_per_unit is not None,
            "Specify --calibration FILE, or both --frame and --meters-per-unit",
        )
        frame = a.frame
        scale = a.meters_per_unit
        ground = 0.0 if a.ground is None else a.ground
    require(
        np.isfinite([scale, ground, a.ceiling, a.span, a.height, a.tolerance]).all()
        and scale > 0
        and a.ceiling > 0.25
        and a.span > a.tolerance > 0
        and a.height > 0,
        "Invalid geometry",
    )
    p = cloud(a.ply, frame, scale, ground, a.ceiling)
    require(0 <= a.min_score <= 24, "Score must be between 0 and 24")
    diagnostics = {}
    items = detect(
        p, a.span, a.height, a.tolerance, a.min_score, diagnostics=diagnostics
    )
    if a.horizontal and items:
        # Broad sky splats can fill the apparent opening of high towers.
        fine = cloud(a.ply, frame, scale, ground, a.ceiling, 0.08)
        items.extend(horizontal(fine, items, a.span, a.min_score))
    a.out.mkdir(parents=True)
    report = dict(
        status="review_required" if items else "no_candidates",
        frame=frame,
        meters_per_unit=scale,
        ground=ground,
        ceiling=a.ceiling,
        span=a.span,
        height=a.height,
        tolerance=a.tolerance,
        min_score=a.min_score,
        horizontal=a.horizontal,
        candidates=items,
    )
    summary = {"status": report["status"], "count": len(items)}
    if not items:
        report["diagnostics"] = summary["diagnostics"] = diagnostics
    (a.out / "candidates.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf8"
    )
    pixel = overlay(p, items, a.out / "candidates.png")
    review(a.out, p, items, pixel, report)
    print(json.dumps(summary, ensure_ascii=sys.stdout.encoding != "utf-8"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(friendly_error(e), file=sys.stderr)
        sys.exit(1)
