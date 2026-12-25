"""Stock Micro visuals with optional native gate timing and aperture fitting."""

import numpy as np

from layout import UP, part
from survey import axes, number, require, unit, vec

MICRO = {756: "MicroStartGrid", 771: "BetaFPVCircle", 773: "BetaFPVFlag",
         777: "NewBeeDroneSquare",
         3413: "WhoopDecalGate"}
# Local X is perpendicular to the face, Z is up. Offsets in metres from bottom pivot.
# ID, lateral offset, height, clear width and height at centre, outer width and height.
# Race-prefab measurements in metres, independent of the game's trigger bounds.
FRAMES = {
    "BetaFPVCircle": (771, 0, .395, .470, .470, .790, .790),
    "WhoopDecalGate": (3413, -.001, .304, .458, .459, .611, .610),
    "NewBeeDroneSquare": (777, -.00980, .39235, .494, .526, .756, .783),
}


def frame_part(name, obj, value):
    kind = value["part"]
    require(kind in FRAMES and obj["kind"] in ("plane", "frame"),
            f"{name}: expected plane or frame and a Micro gate")
    require(value.get("timing", "plane") in ("plane", "native"),
            f"{name}: timing must be plane or native")
    prefab, lateral, height, w, h, outer_w, outer_h = FRAMES[kind]
    width, high = map(number, obj["opening"])
    if "fit" in value:
        require(value["fit"] == "opening" and "scale" not in value,
                f"{name}: use fit=opening or scale, not both")
        if kind == "BetaFPVCircle":
            require(abs(width - high) < 1e-9, f"{name}: circle needs equal width and height")
        # Local X is depth. Match the two in-plane axes without stretching depth.
        scales = [1., width / w, high / h]
        require(all(.01 <= a <= 300 for a in scales), f"{name}: fitted scale out of range")
        sy, sz = (float(np.rint(a * 100)) / 100 for a in scales[1:])
    else:
        require("scale" in value, f"{name}: missing scale or fit")
        scale = number(value["scale"])
        require(.01 <= scale <= 300, f"{name}: invalid Micro scale")
        scales = [scale] * 3
        # Preserve pivot rounding in existing uniform-scale projects.
        sy = sz = round(scale, 2)
    x, y, z = axes(vec(obj["normal"]), vec(obj.get("up", [0, 1, 0]))).T
    basis = np.column_stack((-z, -x, y))
    pivot = vec(obj["center"]) - basis @ [0, lateral * sy, height * sz]
    model = part(prefab, pivot, basis, scales)
    depth, sy, sz = [v / 100 for v in model["trans"]["scale"]]
    return model, dict(timing=value.get("timing", "plane"), scale_xyz=[depth, sy, sz],
                       requested_m=[width, high],
                       opening_m=[round(w * sy, 5), round(h * sz, 5)],
                       outer_m=[round(outer_w * sy, 5), round(outer_h * sz, 5)])


def apply_micro(track, scene, data, spec):
    require(isinstance(spec, dict) and spec and spec.keys() <= {"grid", "gates", "flags"},
            "invalid Micro selection")
    groups, frames, native = {}, {}, {}
    gates = {g['id']: gate for g, gate in zip(data['gates'], track['gates'], strict=True)}
    for key in ("gates", "flags"):
        selected = spec.get(key, {})
        require(isinstance(selected, dict), f"Micro {key} needs an ID mapping")
        for name, value in selected.items():
            require(isinstance(value, dict) and isinstance(value.get("part"), str)
                    and set(value) <= {"part", "scale", "fit", "timing"},
                    f"{name}: invalid Micro selection")
            kind = value["part"]
            matches = [(k, obj) for k in ("gates", "flags") for obj in data.get(k, [])
                       if obj["id"] == name]
            require(len(matches) == 1 and matches[0][0] == key, f"{name}: unknown or ambiguous ID")
            obj = matches[0][1]
            if key == "flags":
                require(kind == "BetaFPVFlag" and set(value) == {"part", "scale"},
                        f"{name}: expected BetaFPVFlag and scale")
                scale = number(value["scale"])
                require(.01 <= scale <= 300, "invalid Micro part or scale")
                side = unit(vec(obj["toward"]) * [1, 0, 1])
                basis = np.column_stack((side, np.cross(UP, side), UP))
                pivot, prefab = vec(obj["base"]), 773
                groups[name] = part(prefab, pivot, basis, [scale] * 3)
            else:
                groups[name], frames[name] = frame_part(name, obj, value)
                if frames[name]["timing"] == "native":
                    require(gates[name]["prefab"] == 88, f"{name}: timing already replaced")
                    native[name] = groups[name]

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
    for name, model in native.items():
        # Keep gate index, start, finish and lap1only on the original record.
        gates[name].update(model)
    track["barriers"] = [grid, *kept, *(m for n, m in groups.items() if n not in native)]
    return dict(grid=grid["prefab"], visuals={n: b["prefab"] for n, b in groups.items()},
                frames=frames, native_gates=list(native), replaced_boxes=len(bars) - len(kept))
