"""Prepare stock block and timing-plane layout data. No access to simulator state."""

import numpy as np

from survey import axes, number, require, unit, vec

COLORS = dict(
    zip(
        "black white red orange yellow green cyan blue purple pink redpink lightblue darkgreen".split(),
        range(2218, 2231),
    )
)
UP = np.array([0.0, 1.0, 0.0])


def quaternion(r):
    # Largest component first for stability at 180 degrees. Storage order w,x,y,z.
    tr = np.trace(r)
    diag = np.r_[1 + tr, 1 - tr + 2 * np.diag(r)]
    i = int(np.argmax(diag))
    skew = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    q = np.r_[diag[0], skew] if i == 0 else np.r_[skew[i - 1], (r + r.T)[i - 1]]
    q[i] = diag[i]
    return np.rint(unit(q) * 1000).astype(int).tolist()


def rotation(q):
    w, x, y, z = unit(np.array(q))
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def part(prefab, pivot, basis, scale):
    p = np.rint(pivot * 100)
    s = np.rint(np.array(scale) * 100)
    require(
        np.all(abs(p) < 30000) and np.all((s >= 1) & (s <= 30000)),
        "stock part out of range",
    )
    return dict(
        prefab=prefab,
        trans=dict(
            pos=p.astype(int).tolist(),
            rot=quaternion(basis),
            scale=s.astype(int).tolist(),
        ),
    )


def build(data):
    require(data["version"] == 1, "unsupported version")
    start = data["start"]
    f = unit(vec(start["forward"]) * [1, 0, 1])
    grid = part(
        90, vec(start["position"]), np.column_stack((f, np.cross(UP, f), UP)), [1] * 3
    )
    bars, gates, names, boxes = [grid], [], [], []
    entry = data.get("entry_count", 0)
    require(
        type(entry) is int and 0 <= entry <= len(data["gates"]) - 2,
        "need at least two lap gates",
    )

    def block(name, c, r, size, color):
        require(color in COLORS, "unsupported color " + str(color))
        obj = part(COLORS[color], c - r[:, 1] * size[1] / 2, r, size)
        bars.append(obj)
        tr = obj["trans"]
        rot = rotation(tr["rot"])
        dims = np.array(tr["scale"]) / 100
        center = np.array(tr["pos"]) / 100 + rot[:, 1] * dims[1] / 2
        boxes.append(
            dict(
                id=name,
                center=center.tolist(),
                axes=rot.T.tolist(),
                size=dims.tolist(),
                color=color,
            )
        )

    for i, item in enumerate(data["gates"]):
        name = item["id"]
        require(
            isinstance(name, str) and name.strip() and name not in names,
            "empty or duplicate gate id",
        )
        names.append(name)
        c = vec(item["center"])
        r = axes(vec(item["normal"]), vec(item.get("up", [0, 1, 0])))
        x, y, z = r.T
        w, h = map(number, item["opening"])
        gate = part(88, c - y * h / 2, np.column_stack((-z, -x, y)), [1, w / 2, h / 2])
        gate.update(gate=i, start=i == entry, finish=i == entry, lap1only=i < entry)
        gates.append(gate)
        kind = item["kind"]
        require(kind in ("frame", "arch", "plane"), "unknown gate kind")
        if kind == "plane":
            continue
        t = number(item.get("thickness", 0.12))
        color = item.get("color", "cyan")
        for side in [-1, 1]:
            block(name, c + side * x * (w + t) / 2, r, [t, h, t], color)
            if side == 1 or kind == "frame":
                block(name, c + side * y * (h + t) / 2, r, [w + 2 * t, t, t], color)
    for obj in data.get("blocks", []):
        require(isinstance(obj["id"], str) and obj["id"].strip(), "block needs id")
        block(
            obj["id"],
            vec(obj["center"]),
            axes(vec(obj["normal"]), vec(obj.get("up", [0, 1, 0]))),
            vec(obj["size"]),
            obj["color"],
        )
    return dict(gates=gates, barriers=bars), names, boxes


def planes(track, names):
    for name, gate in zip(names, track["gates"], strict=True):
        tr = gate["trans"]
        n, x, y = rotation(tr["rot"]).T
        w, h = np.array(tr["scale"][1:]) / 100
        c = np.array(tr["pos"]) / 100 + y * h
        yield dict(
            id=name,
            center=c.tolist(),
            normal=(-n).tolist(),
            up=y.tolist(),
            right=(-x).tolist(),
            half=[float(w), float(h)],
        )
