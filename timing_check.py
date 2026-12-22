"""Compare timing rectangles with independently encoded front contours."""
import numpy as np


def area(points):
    if len(points) < 3:
        return 0.0
    x, y = np.asarray(points).T
    return abs(float(x @ np.roll(y, 1) - y @ np.roll(x, 1))) / 2


def clip(points, half):
    for axis, limit in enumerate(half):
        for sign in (-1, 1):
            if not len(points):
                return []
            out = []
            for a, b in zip(points, np.roll(points, -1, axis=0)):
                m, n = sign * a[axis] - limit, sign * b[axis] - limit
                if m <= 0:
                    out.append(a)
                if (m <= 0) != (n <= 0):
                    out.append(a + (b - a) * m / (m - n))
            points = out
    return out


def contour(gate, face, beams, boxes):
    name = gate["id"]
    basis = np.array([face["right"], face["up"], face["normal"]]).T

    def local(point):
        return (np.asarray(point) - face["center"]) @ basis

    if gate["kind"] == "frame":
        # Stock rectangle: inner edges of posts and rails in the timing basis.
        parts = boxes.get(name, [])
        if len(parts) != 4:
            return None
        limits = []
        for axis in (0, 1):
            edges = []
            for part in parts:
                dims = np.array(part["size"])
                if np.argmax(dims[:2]) != 1 - axis:
                    continue
                pos = local(part["center"])
                if abs(pos[2]) > .02:
                    return None
                edges.append(pos[axis] - np.sign(pos[axis]) * dims[axis] / 2)
            if len(edges) != 2 or min(edges) >= 0 or max(edges) <= 0:
                return None
            limits.append(sorted(edges))
        (l, r), (b, t) = limits
        return "frame", np.array([[l, b], [r, b], [r, t], [l, t]])

    if gate["kind"] != "plane":
        return None
    group = beams.get(name, {})
    if len(group) < 3 or sorted(group) != list(range(len(group))):
        return None
    segments = []
    for i in range(len(group)):
        beam = group[i]
        parts = boxes.get(beam["id"], [])
        if len(parts) != 1:
            return None
        obj = parts[0]
        v = np.array(obj["axes"][1]) * obj["size"][1] / 2
        segments.append([local(obj["center"] - v), local(obj["center"] + v)])
    # Require a directed closed loop. Average endpoints after cm quantization.
    a, b = np.array(segments).transpose(1, 0, 2)
    prev = np.roll(b, 1, axis=0)
    if np.max(np.abs([a[:, 2], b[:, 2]])) > .02:
        return None
    if np.max(np.linalg.norm(a - prev, axis=1)) > .025:
        return None
    pts = ((a + prev) / 2)[:, :2]
    # Rounding can make a real arc locally concave. Reject crossing edges.
    def side(u, v, w):
        x, y = v - u
        return x * (w[1] - u[1]) - y * (w[0] - u[0])

    edges = list(zip(pts, np.roll(pts, -1, axis=0)))
    for i, (u, v) in enumerate(edges):
        for j in range(i + 2, len(edges)):
            if i == 0 and j == len(edges) - 1:
                continue
            w, z = edges[j]
            if np.any(np.maximum(u, v) < np.minimum(w, z)) or np.any(
                np.maximum(w, z) < np.minimum(u, v)
            ):
                continue
            if side(u, v, w)*side(u, v, z) <= 0 and side(w, z, u)*side(w, z, v) <= 0:
                return None
    return "beam", pts


def inspect_planes(data, faces, boxes):
    by_id, beams = {}, {}
    for obj in boxes:
        by_id.setdefault(obj["id"], []).append(obj)
    for beam in data.get("beams", []):
        key, _, index = beam["id"].rpartition("-")
        if index.isdecimal() and len(index) < 8:
            beams.setdefault(key, {})[int(index)] = beam
    results = []
    for gate, f in zip(data["gates"], faces, strict=True):
        row = dict(id=f["id"], status="unchecked", issues=[])
        results.append(row)
        result = contour(gate, f, beams, by_id)
        if result is None:
            continue
        source, pts = result
        full = area(pts)
        if full < 1e-8:
            continue
        overlap = area(clip(pts, f["half"]))
        rect = 4 * float(np.prod(f["half"]))
        miss = max(0, 1 - overlap / full)
        excess = max(0, 1 - overlap / rect)
        if miss > 1e-8:
            row["issues"].append("miss")
        if excess > 1e-8:
            row["issues"].append("outside")
        row.update(source=source, outline=pts.tolist(), missed_fraction=miss,
                   outside_fraction=excess, status="review" if row["issues"] else "covered")
    return results
