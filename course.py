"""Local FPV course reconstruction CLI."""

import argparse
import csv
import json
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np

from timing_check import inspect_planes
from layout import build, check_project, planes
from survey import friendly_error, measure, number, require, unit, vec


def read_flight(file):
    synthetic = False
    samples = []
    with file.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            synthetic |= row.get("source") == "synthetic"
            samples.append([float(row[k]) for k in ("t", "x", "y", "z")])
    path = np.array(samples)
    require(
        len(path) >= 2 and np.isfinite(path).all() and (np.diff(path[:, 0]) > 0).all(),
        "need at least two finite t,x,y,z rows with increasing seconds",
    )
    return path, synthetic


def path_csv(file):
    return read_flight(file)[0]


def audit(faces, boxes, path, expected, radius, max_gap, entry=0):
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
    # A launch-only plane can share the finish approach with a lap gate.
    ignored = []
    if entry:
        start_id = faces[entry]["id"]
        first = next((e["t"] for e in events if e["id"] == start_id and e["forward"]), None)
        if first is not None:
            launch = {f["id"] for f in faces[:entry]}
            hits = {e["t"] for e in events if e["id"] in launch and e["forward"] and e["t"] < first}
            kept = []
            for e in events:
                inactive = e["id"] in launch and e["t"] > first
                shared = e["id"] == faces[-1]["id"] and e["forward"] and e["t"] in hits
                (ignored if inactive or shared else kept).append(e)
            events = kept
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
        inactive_crossings=ignored,
        warnings=warnings,
        radius_m=radius,
        max_gap_s=max_gap,
    )


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)


def resolve(data, survey):
    """Turn four measured inside corners into a directed rectangular aperture."""
    check_project(data)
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


def lap_route(names, entry, laps):
    """Entry gates once, then complete laps closed by the lap start."""
    require(type(laps) is int and laps > 0, "laps must be a positive integer")
    loop = names[entry:]
    require(laps * len(loop) <= 10000, "too many crossings")
    return names[:entry] + loop * laps + loop[:1]


def matching_laps(events, names, entry):
    """Number of complete laps the crossings describe exactly, or None."""
    ids = [e["id"] for e in events]
    laps, rest = divmod(len(ids) - entry - 1, len(names) - entry)
    if laps < 1 or rest or laps * (len(names) - entry) > 10000:
        return None
    return laps if ids == lap_route(names, entry, laps) else None


def generate(data, path=None, laps=None):
    """Screen a path. An explicit lap count replaces the project's expected list."""
    track, names, boxes = build(data)
    faces = list(planes(track, names))
    entry = data.get("entry_count", 0)
    expected = data.get("expected", lap_route(names, entry, 1))
    if laps is not None:
        expected = lap_route(names, entry, laps)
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
            entry=entry if expected[:entry+1] == names[:entry+1] else 0,
        )
        found = matching_laps(report["events"], names, entry)
        if found and "crossing order or count" in report["warnings"]:
            report["warnings"].append(
                f"path holds {found} complete lap(s), add --laps {found} to check them"
            )
    # Clip-specific expectations may describe only part of a lap. Only time
    # complete circuits in the design order, after a clean screening.
    report["laps"] = []
    if report["status"] == "pass":
        events = report["events"]
        loop = names[entry:]
        for i, event in enumerate(events):
            if event["id"] != loop[0] or i + len(loop) >= len(events):
                continue
            if expected[i : i + len(loop) + 1] == loop + loop[:1]:
                end = events[i + len(loop)]["t"]
                report["laps"].append(
                    {
                        "start_s": event["t"],
                        "end_s": end,
                        "time_s": round(end - event["t"], 6),
                    }
                )
    # Advisory only: launch geometry cannot determine the race organiser's rules.
    timing = faces[entry]
    direction = vec(data["start"]["forward"])
    delta = np.array(timing["center"]) - vec(data["start"]["position"])
    review_entry = not entry and (np.dot(direction, timing["normal"]) <= 0
                                  or np.dot(delta, timing["normal"]) <= 0)
    report["launch"] = dict(entry_only=names[:entry], timing=names[entry],
                            review_approach=bool(review_entry))
    report["timing_checks"] = inspect_planes(data, faces, boxes)
    scene = dict(
        faces=faces,
        boxes=boxes,
        start=data["start"],
        report=report,
        path=[] if path is None else path.tolist(),
    )
    return track, scene


def draft_course(data, default_opening=None, kind=None, entry_count=0):
    """Build an editable course.json draft from reviewed-gates.json or reviewed-passes.json."""
    require(isinstance(data, dict), "expected a JSON object")
    if "gates" in data:
        raw_items = data["gates"]
        source_kind = "reviewed-gates.json"
    elif "passes" in data:
        raw_items = data["passes"]
        source_kind = "reviewed-passes.json"
    else:
        raise ValueError(
            "expected 'gates' (from review.html) or 'passes' (from route.html)"
        )
    require(
        isinstance(raw_items, list) and len(raw_items) >= 2,
        "need at least two reviewed gates/passes to draft a course",
    )
    fallback_opening = None
    if default_opening is not None:
        w, h = map(number, default_opening)
        require(w > 0 and h > 0, "opening dimensions must be positive")
        fallback_opening = [w, h]
    else:
        fallback_opening = [2.0, 2.0]

    gates = []
    seen = {}
    placeholder_openings = []
    kept_planes = []
    notes = [
        "# Draft course notes / ドラフト確認メモ",
        "",
        f"- Source: `{source_kind}` ({len(raw_items)} passes)",
        "- `start.position` and `start.forward` are provisional placeholders placed 4 m before the first gate. Update them to the actual launch pad.",
        "- `start`（発進位置・向き）は最初のゲートの4m手前に仮配置しています。実測の発進台に合わせて修正してください。",
    ]
    for i, item in enumerate(raw_items, 1):
        where = f"{source_kind} item {i}"
        require(isinstance(item, dict), f"{where}: expected a JSON object")
        absent = [k for k in ("center", "normal") if k not in item]
        require(not absent, f"{where}: missing {', '.join(absent)}")
        base_id = str(item.get("id") or f"G{i:02d}").strip() or f"G{i:02d}"
        seen[base_id] = seen.get(base_id, 0) + 1
        gate_id = base_id if seen[base_id] == 1 else f"{base_id}_{seen[base_id]}"
        center = vec(item["center"]).tolist()
        normal = unit(vec(item["normal"])).tolist()
        entry = {
            "id": gate_id,
            "kind": item.get("kind") or "plane",
            "center": [round(v, 4) for v in center],
            "normal": [round(v, 6) for v in normal],
        }
        if item.get("up") is not None:
            entry["up"] = [round(v, 6) for v in unit(vec(item["up"])).tolist()]
        if "opening" in item and item["opening"] is not None:
            ow, oh = map(number, item["opening"])
            require(ow > 0 and oh > 0, f"invalid opening for {gate_id}")
            entry["opening"] = [round(ow, 4), round(oh, 4)]
        else:
            entry["opening"] = list(fallback_opening)
            placeholder_openings.append(gate_id)
        # One frame per opening. Shafts and repeated passes keep the plane only.
        if kind in ("arch", "frame"):
            repeat = any(
                g["kind"] != "plane"
                and np.linalg.norm(np.subtract(g["center"], entry["center"])) < 0.5
                for g in gates
            )
            level = abs(normal[1]) > 0.7
            entry["kind"] = "plane" if repeat or level else kind
            if repeat or level:
                kept_planes.append(gate_id)
        elif kind:
            entry["kind"] = kind
        gates.append(entry)

    require(type(entry_count) is int and 0 <= entry_count <= len(gates) - 2,
            "entry_count must leave at least two lap gates")
    for gate in gates[:entry_count]:
        gate["kind"] = "plane"
    notes.append(f"- 初回専用 {entry_count} 面（plane）。計測開始は {gates[entry_count]['id']}。"
                 "コース図の発進経路と旗の通過側を確認。必要なら gates の先頭に専用面を追加し、"
                 "entry_count を設定。周回用の旗判定とは分けてください。")
    first = gates[0]
    horiz = np.array([first["normal"][0], 0.0, first["normal"][2]], dtype=float)
    if np.linalg.norm(horiz) < 1e-6:
        alt = first.get("up", [0.0, 0.0, 1.0])
        horiz = np.array([alt[0], 0.0, alt[2]], dtype=float)
    if np.linalg.norm(horiz) < 1e-6:
        horiz = np.array([0.0, 0.0, 1.0], dtype=float)
    forward = unit(horiz)
    start_pos = np.array(first["center"], dtype=float) - forward * 4.0
    start_pos[1] = 0.16

    if placeholder_openings:
        notes.append(
            f"- Provisional opening {fallback_opening} m was applied to: {', '.join(placeholder_openings)}. Measure the real clear width/height before trusting clearance or collision checks."
        )
        notes.append(
            f"- 仮の開口内寸 {fallback_opening} m を設定しました（対象: {', '.join(placeholder_openings)}）。実測の内寸に置き換えてから検証してください。"
        )
    if all(g["kind"] == "plane" for g in gates):
        notes.append(
            "- Every gate is `plane` (timing only, nothing visible). VelociDrone needs visible parts: set `kind` to `arch` or `frame`, re-run draft with `--kind arch`, or add `blocks`/`beams`."
        )
        notes.append(
            "- 全ゲートが `plane`（計時面のみで見た目なし）です。VelociDrone に登録するには `kind` を `arch` か `frame` にするか、`--kind arch` を付けて作り直すか、`blocks`・`beams` を追加してください。"
        )
    elif kind in ("arch", "frame"):
        notes.append(
            f"- `{kind}` is a provisional stock frame around each opening, not a measured structure. Check it against the footage."
        )
        notes.append(
            f"- `{kind}` は開口の周りに置いた仮の標準枠です。実物の形とは映像で照合してください。"
        )
    if kept_planes:
        notes.append(
            f"- Kept as `plane` (repeated opening or horizontal shaft) / `plane` のまま（同じ開口の再通過・水平開口）: {', '.join(kept_planes)}"
        )
    notes.extend(
        [
            "- Next step / 次の手順:",
            "  1. Review `course.json` (`start`, `opening`, `entry_count`, gate `kind`/`color`).",
            "  2. Run `python course.py build <this-folder>/course.json --path <flight.csv> --out build/preview`.",
            "  3. Open `build/preview/index.html` to verify pass order, direction and clearance.",
        ]
    )
    project = {
        "version": 1,
        "start": {
            "position": [round(float(v), 4) for v in start_pos],
            "forward": [round(float(v), 6) for v in forward],
        },
        "gates": gates,
    }
    project["entry_count"] = entry_count
    return project, "\n".join(notes)


def preview_files(track, scene):
    html = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    return {
        "layout.json": encode(track),
        "report.json": encode(scene["report"]),
        "index.html": html.replace("/*SCENE*/", encode(scene).replace("<", r"\u003c")),
    }


def write_output(out, files, status):
    out.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        (out / name).write_text(content + "\n", encoding="utf-8")
    print(status, out)
    return 2 if status == "review" else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["measure", "build", "draft"])
    parser.add_argument("project", type=Path)
    parser.add_argument(
        "--path", type=Path, help="metric flight CSV with t,x,y,z columns"
    )
    parser.add_argument(
        "--points", type=Path, help="aligned points.json for gate corners"
    )
    parser.add_argument(
        "--opening",
        type=float,
        nargs=2,
        metavar=("WIDTH", "HEIGHT"),
        help="provisional clear opening (m) for draft when source omits opening",
    )
    parser.add_argument(
        "--kind",
        choices=["plane", "arch", "frame"],
        help="draft gates as timing planes or visible stock frames",
    )
    parser.add_argument(
        "--laps",
        type=int,
        help="complete laps in --path, replaces the project's expected list",
    )
    parser.add_argument("--out", type=Path, required=True, help="new directory")
    parser.add_argument("--veloci-placement", action="store_true",
                        help="preview BlankCanvas placement offline (build only)")
    parser.add_argument("--review", type=Path, help="optional pass and decor rules JSON for build")
    parser.add_argument("--entry-count", type=int, help="draft: first N reviewed passes are launch-only planes")
    args = parser.parse_args(argv)
    try:
        require(args.entry_count is None or args.command == "draft", "--entry-count needs draft")
        require(not args.review or args.command == "build", "review needs build")
        require(not args.veloci_placement or args.command == "build", "placement needs build")
        data = json.loads(args.project.read_text(encoding="utf-8-sig"))
        require(
            args.kind is None or args.command == "draft", "--kind applies to draft only"
        )
        require(
            args.laps is None or (args.command == "build" and args.path),
            "--laps applies to build with --path only",
        )
        if args.command == "measure":
            require(
                args.path is None and args.points is None and args.opening is None,
                "--points, --path and --opening do not apply to measure",
            )
            files = {"points.json": encode(measure(data))}
            status = "measured"
        elif args.command == "draft":
            require(
                args.path is None and args.points is None,
                "--points and --path apply to build only",
            )
            draft, note_text = draft_course(data, args.opening, args.kind, args.entry_count or 0)
            files = {
                "course.json": encode(draft),
                "draft-notes.md": note_text,
            }
            status = "draft"
        else:
            require(args.opening is None, "--opening applies to draft only")
            survey = (
                json.loads(args.points.read_text(encoding="utf-8-sig"))
                if args.points
                else None
            )
            data = resolve(data, survey)
            path, synthetic = read_flight(args.path) if args.path else (None, False)
            if args.veloci_placement:
                from veloci import placement
                data, path = placement(data, path)
            track, scene = generate(data, path, args.laps)
            if args.veloci_placement:
                scene["report"]["placement"] = "BlankCanvas"
            if args.review:
                from venue_review import review
                review(scene, json.loads(args.review.read_text(encoding="utf-8-sig")),
                       path, number(data.get("radius_m", .15)))
                for group in scene["report"]["decor"]:
                    print("Decor", group["name"], group["status"], group.get("part", ""),
                          round(group.get("clearance_m", 0), 3) if "part" in group else "")
            launch = scene["report"]["launch"]
            print("Entry only:", launch["entry_only"], "Timing:", launch["timing"])
            if launch["review_approach"]:
                print("発進方向と計測面の関係を確認。初回専用の判定が必要なら entry_count を設定してください。")
            checks = scene["report"]["timing_checks"]
            print("Timing coverage:", sum(c["status"] != "unchecked" for c in checks),
                  "/", len(checks), "checked")
            for c in checks:
                if c["issues"]:
                    print(c["id"], ",".join(c["issues"]), f"uncovered {c['missed_fraction']:.2%}",
                          f"outside {c['outside_fraction']:.2%}")
            if synthetic:
                scene["report"]["synthetic"] = True
            status = scene["report"]["status"]
            files = preview_files(track, scene)
        return write_output(args.out, files, status)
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
        print("error:", friendly_error(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
