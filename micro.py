"""Optional stock Micro visuals. Timing stays on independent course planes."""

import numpy as np

from layout import UP, part
from survey import axes, number, require, unit, vec

MICRO = {756: "MicroStartGrid", 771: "BetaFPVCircle", 773: "BetaFPVFlag",
         3413: "WhoopDecalGate"}
# Local X is perpendicular to the face, Z is up. Offsets in metres from bottom pivot.
FRAMES = {"BetaFPVCircle": (771, 0, .395), "WhoopDecalGate": (3413, -.001, .304)}


def apply_micro(track, scene, data, spec):
    require(isinstance(spec, dict) and spec and spec.keys() <= {"grid", "gates", "flags"},
            "invalid Micro selection")
    groups = {}
    for key in ("gates", "flags"):
        selected = spec.get(key, {})
        require(isinstance(selected, dict), f"Micro {key} needs an ID mapping")
        for name, value in selected.items():
            require(isinstance(value, dict) and set(value) == {"part", "scale"},
                    f"{name}: expected part and scale")
            kind, scale = value["part"], number(value["scale"])
            require(isinstance(kind, str) and 0.01 <= scale <= 300, "invalid Micro part or scale")
            matches = [(k, obj) for k in ("gates", "flags") for obj in data.get(k, [])
                       if obj["id"] == name]
            require(len(matches) == 1 and matches[0][0] == key, f"{name}: unknown or ambiguous ID")
            obj = matches[0][1]
            if key == "flags":
                require(kind == "BetaFPVFlag", "expected BetaFPVFlag")
                side = unit(vec(obj["toward"]) * [1, 0, 1])
                basis = np.column_stack((side, np.cross(UP, side), UP))
                pivot, prefab = vec(obj["base"]), 773
            else:
                require(kind in FRAMES and obj["kind"] in ("plane", "frame"),
                        f"{name}: expected plane or frame and a Micro gate")
                prefab, lateral, height = FRAMES[kind]
                x, y, z = axes(vec(obj["normal"]), vec(obj.get("up", [0, 1, 0]))).T
                basis = np.column_stack((-z, -x, y))
                pivot = vec(obj["center"]) - basis @ [0, lateral, height] * round(scale, 2)
            groups[name] = part(prefab, pivot, basis, [scale] * 3)

    grid, *bars = track["barriers"]
    boxes = scene["boxes"]
    require(len(bars) == len(boxes), "Micro proxy count mismatch")
    require(groups or "grid" in spec, "empty Micro selection")
    for name in groups:
        require(any(b["id"] == name for b in boxes), f"{name}: missing visible proxy")
        for obj in data.get("flags", []) + data.get("gates", []):
            if obj["id"] == name and obj.get("kind") != "plane":
                require(not any(b["id"] == name for k in ("beams", "blocks") for b in data.get(k, [])),
                        f"{name}: proxy ID collision")
    if "grid" in spec:
        require(spec["grid"] == "MicroStartGrid" and grid["prefab"] == 90,
                "expected MicroStartGrid and default start")
        grid["prefab"] = 756
    kept = [bar for bar, b in zip(bars, boxes) if b["id"] not in groups]
    track["barriers"] = [grid, *kept, *groups.values()]
    return dict(grid=grid["prefab"], visuals={n: b["prefab"] for n, b in groups.items()},
                replaced_boxes=len(bars) - len(kept))
