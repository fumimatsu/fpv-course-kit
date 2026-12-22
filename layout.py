"""Prepare stock block and timing-plane layout data. No access to simulator state."""

from difflib import get_close_matches

import numpy as np

from survey import axes, number, require, unit, vec

COLORS = dict(
    zip(
        "black white red orange yellow green cyan blue purple pink redpink lightblue darkgreen".split(),
        range(2218, 2231),
    )
)
UP = np.array([0.0, 1.0, 0.0])
POLY = dict(
    zip(
        "ochre brick plum leaf slate apricot silver brown steel gold".split(),
        range(3403, 3413),
    )
)


# Required, then optional keys. Keys starting with "_" are free for private notes.
PROJECT = (
    ("version", "start", "gates"),
    ("entry_count", "expected", "blocks", "flags", "beams", "radius_m", "max_gap_s"),
)
ITEMS = dict(
    start=(("position", "forward"), ("grid_scale",)),
    gates=(
        ("id", "kind", "normal", "center", "opening"),
        ("up", "corners", "color", "thickness"),
    ),
    flag_pass=(("id", "kind", "normal", "flag", "side", "range_m", "height_m"), ()),
    blocks=(("id", "center", "normal", "size", "color"), ("up",)),
    flags=(("id", "base", "toward", "size", "color"), ()),
    beams=(("id", "a", "b", "front", "section", "color"), ()),
)


def check_keys(item, spec, where):
    needed, extra = spec
    require(isinstance(item, dict), f"{where}: expected a JSON object")
    for key in item:
        if key in needed or key in extra or key.startswith("_"):
            continue
        close = get_close_matches(key.lower(), needed + extra, 1, 0.7)
        hint = f", did you mean '{close[0]}'?" if close else ""
        raise ValueError(f"{where}: unknown key '{key}'{hint}")
    if "corners" in item:
        needed = [k for k in needed if k not in ("center", "opening")]
    missing = [k for k in needed if k not in item]
    require(not missing, f"{where}: missing {', '.join(missing)}")


def check_project(data):
    """Reject misspelled or missing keys before they silently change a course."""
    check_keys(data, PROJECT, "course")
    check_keys(data["start"], ITEMS["start"], "start")
    for group in ("gates", "blocks", "flags", "beams"):
        items = data.get(group, [])
        require(isinstance(items, list), f"{group}: expected a list")
        for i, item in enumerate(items, 1):
            name = item.get("id") if isinstance(item, dict) else None
            where = f"{group} #{i}" + (f" ({name})" if name else "")
            spec = ITEMS[group]
            if group == "gates" and isinstance(item, dict) and item.get("kind") == "flag":
                spec = ITEMS["flag_pass"]
            check_keys(item, spec, where)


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


def flag_plane(item, flags):
    """Build a vertical timing rectangle on the specified side of a pole."""
    ref = item["flag"]
    matches = [f for f in flags if f["id"] == ref]
    require(isinstance(ref, str) and len(matches) == 1, f"Missing or ambiguous flag: {ref}")
    side = item["side"]
    require(side in ("left", "right"), "flag side must be left or right")
    normal = unit(vec(item["normal"]))
    require(abs(normal[1]) < 1e-9, "flag normal must be horizontal")
    across = np.cross(UP, normal) * (1 if side == "right" else -1)
    near, far = map(number, item["range_m"])
    low, high = map(number, item["height_m"])
    require(0 <= near < far and 0 <= low < high, "invalid flag range or height")
    center = vec(matches[0]["base"]) + across * ((near + far) / 2) + UP * ((low + high) / 2)
    return dict(kind="plane", center=center.tolist(), normal=normal.tolist(), opening=[far - near, high - low])


def build(data):
    check_project(data)
    require(data["version"] == 1, "unsupported version")
    start = data["start"]
    f = unit(vec(start["forward"]) * [1, 0, 1])
    scale = number(start.get("grid_scale", 1))
    require(0.01 <= scale <= 1, "grid_scale must be between 0.01 and 1")
    grid = part(
        90, vec(start["position"]), np.column_stack((f, np.cross(UP, f), UP)), [scale] * 3
    )
    bars, gates, names, boxes = [grid], [], [], []
    entry = data.get("entry_count", 0)
    require(
        type(entry) is int and 0 <= entry <= len(data["gates"]) - 2,
        "need at least two lap gates",
    )

    def block(name, c, r, size, color):
        require(color in COLORS or color in POLY, "unsupported color " + str(color))
        pivot = c - r[:, 1] * size[1] / 2
        poly = color in POLY
        if poly:
            obj = part(
                POLY[color],
                pivot,
                np.column_stack((r[:, 0], -r[:, 2], r[:, 1])),
                np.asarray(size)[[0, 2, 1]],
            )
        else:
            obj = part(COLORS[color], pivot, r, size)
        bars.append(obj)
        tr = obj["trans"]
        rot = rotation(tr["rot"])
        dims = np.array(tr["scale"]) / 100
        if poly:
            rot = np.column_stack((rot[:, 0], rot[:, 2], -rot[:, 1]))
            dims = dims[[0, 2, 1]]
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
        if item["kind"] == "flag":
            item = flag_plane(item, data.get("flags", []))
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
    for flag in data.get("flags", []):
        name = flag["id"]
        require(isinstance(name, str) and name.strip(), "flag needs id")
        base = vec(flag["base"])
        w, h = map(number, flag["size"])
        require(w > 0.1 and h > 0.4, "invalid flag size")
        side = unit(vec(flag["toward"]) * [1, 0, 1])
        r = np.column_stack((side, UP, np.cross(side, UP)))
        block(name, base + UP * h / 2, r, [0.055, h, 0.055], "white")
        for k in range(6):
            width = w * (1 - 0.025 * k * k)
            block(
                name,
                base + UP * h * (0.45 + 0.1 * k) + side * width / 2,
                r,
                [width, 0.1 * h, 0.035],
                "white" if k == 2 else flag["color"],
            )
    for beam in data.get("beams", []):
        name = beam["id"]
        require(isinstance(name, str) and name.strip(), "beam needs id")
        a, b = vec(beam["a"]), vec(beam["b"])
        y = unit(b - a)
        x = unit(np.cross(y, vec(beam["front"])))
        width, depth = map(number, beam["section"])
        block(
            name,
            (a + b) / 2,
            np.column_stack((x, y, np.cross(x, y))),
            [width, np.linalg.norm(b - a), depth],
            beam["color"],
        )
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
