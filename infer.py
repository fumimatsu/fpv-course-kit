"""Infer course passes from DVR-derived, registered Y-up poses."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from course import path_csv
from survey import friendly_error, number, require, vec


def crossings(
    path, meta, start, end, max_gap=0.16, max_speed=40, edge=0.18, cosine=0.60
):
    time = path[:, 0]
    result = []
    gaps = []
    steps = np.diff(path[:, 1:], axis=0)
    lengths = np.linalg.norm(steps, axis=1)
    dt = np.diff(time)
    for j in np.flatnonzero((dt > max_gap + 1e-8) | (lengths > max_speed * dt)):
        if time[j] < end and time[j + 1] > start:
            gaps.append([float(time[j]), float(time[j + 1])])
    for g in meta["candidates"]:
        n = np.array(g["normal_axis"], float)
        up = g.get("up", [0, 1, 0])
        r = np.cross(up, n)
        pos = path[:, 1:] - g["center"]
        d = pos @ n
        ids = np.flatnonzero(abs(d) > 1e-8)
        for j, k in zip(ids[:-1], ids[1:]):
            if d[j] * d[k] >= 0:
                continue
            step = pos[k] - pos[j]
            f = -d[j] / (d[k] - d[j])
            at = time[j + 1] if k > j + 1 else time[j] + f * (time[k] - time[j])
            if not start <= at < end:
                continue
            hit = pos[j + 1] if k > j + 1 else pos[j] + f * step
            x, y = abs(hit @ r), abs(hit @ up)
            margin = min(
                g["post_span_m"] / 2 - x, g.get("height_m", meta["height"]) / 2 - y
            )
            if margin < 0:
                continue
            angle = abs(step @ n) / np.linalg.norm(step)
            flags = []
            if k - j > 2:
                flags.append("on_plane")
            if time[k] - time[j] > max_gap + 1e-8:
                flags.append("gap")
            if np.any(lengths[j:k] > max_speed * dt[j:k]):
                flags.append("jump")
            if angle < cosine:
                flags.append("glancing")
            if margin < edge:
                flags.append("edge")
            if abs(d[j] - d[k]) / (time[k] - time[j]) < 0.7:
                flags.append("slow")
            result.append(
                dict(
                    id=g["id"],
                    t=round(float(at), 5),
                    sign=1 if d[k] > 0 else -1,
                    margin=round(float(margin), 4),
                    alignment=round(float(angle), 4),
                    flags=flags,
                )
            )
    result.sort(key=lambda a: a["t"])
    return dict(events=result, gaps=gaps, start=float(start), end=float(end))


def consensus(laps, min_laps):
    occurrences = defaultdict(list)
    for i, lap in enumerate(laps):
        counts = Counter()
        for e in lap["events"]:
            if e["flags"]:
                continue
            key = e["id"], e["sign"]
            counts[key] += 1
            occurrences[key + (counts[key],)].append((i, e["t"]))
    chosen = {k: dict(v) for k, v in occurrences.items() if len(v) >= min_laps}
    if len(laps) == 1:
        rows = []
        previous = None
        for k, v in chosen.items():
            flags = []
            if (k[0], -k[1], 1) in occurrences:
                flags.append("both_directions_seen")
            if k[2] > 1:
                flags.append("repeat")
            if previous is not None and v[0] - previous <= 0.025:
                flags.append("uncertain_order")
                if "uncertain_order" not in rows[-1]["flags"]:
                    rows[-1]["flags"].append("uncertain_order")
            rows.append(
                dict(id=k[0], sign=k[1], occurrence=k[2], votes=1, times=v, flags=flags)
            )
            previous = v[0]
        return rows
    # Strongest shared precedence pairs first. Reject edges creating cycles.
    graph = {k: set() for k in chosen}
    issues = defaultdict(set)
    edges = []
    for a, x in chosen.items():
        for b, y in chosen.items():
            if a >= b:
                continue
            delta = [y[i] - x[i] for i in x.keys() & y.keys()]
            good = sum(v > 0.025 for v in delta)
            bad = sum(v < -0.025 for v in delta)
            if delta and (good and bad or good + bad < len(delta)):
                issues[a].add("conflicting_order")
                issues[b].add("conflicting_order")
            if good != bad:
                u, v = (a, b) if good > bad else (b, a)
                edges.append((-abs(good - bad), u, v))

    def before(a, b):
        seen = set()
        stack = [a]
        while stack:
            k = stack.pop()
            if k == b:
                return True
            if k not in seen:
                seen.add(k)
                stack.extend(graph[k])
        return False

    for _, a, b in sorted(edges):
        if not before(b, a):
            graph[a].add(b)
        else:
            issues[a].add("cycle")
            issues[b].add("cycle")
    for a in chosen:
        if (a[0], -a[1], 1) in occurrences:
            issues[a].add("both_directions_seen")
        if a[2] > 1:
            issues[a].add("repeat")
        for b in chosen:
            if a < b and not before(a, b) and not before(b, a):
                issues[a].add("uncertain_order")
                issues[b].add("uncertain_order")
    todo = set(chosen)
    order = []
    while todo:
        ready = todo - set().union(*(graph[k] for k in todo))
        if len(ready) > 1:
            for k in ready:
                issues[k].add("uncertain_order")
        key = min(
            ready,
            key=lambda k: (
                np.median(
                    [
                        (t - laps[i]["start"]) / (laps[i]["end"] - laps[i]["start"])
                        for i, t in chosen[k].items()
                    ]
                ),
                k,
            ),
        )
        order.append(key)
        todo.remove(key)
    return [
        dict(
            id=k[0],
            sign=k[1],
            occurrence=k[2],
            votes=len(chosen[k]),
            times=chosen[k],
            flags=sorted(issues[k]),
        )
        for k in order
    ]


def infer(meta, inputs, min_laps, max_gap=0.16, max_speed=40, edge=0.18, cosine=0.6):
    require(1 <= min_laps <= len(inputs), "Invalid lap support")
    require(
        np.isfinite([max_gap, max_speed, edge, cosine]).all()
        and min(max_gap, max_speed) > 0
        and 0 <= cosine <= 1
        and edge >= 0,
        "Invalid thresholds",
    )
    gates = {}
    require(number(meta["height"]) > 2 * edge, "Invalid frame height or edge allowance")
    for g in meta["candidates"]:
        name = g["id"]
        require(
            isinstance(name, str) and name and name not in gates,
            "Missing or duplicate ID",
        )
        vec(g["center"])
        n = vec(g["normal_axis"])
        up = vec(g.get("up", [0, 1, 0]))
        require(
            abs(n @ up) < 1e-5
            and abs(np.linalg.norm(n) - 1) < 1e-5
            and abs(np.linalg.norm(up) - 1) < 1e-5,
            "Expected perpendicular unit normal and up axes",
        )
        require(
            number(g.get("height_m", meta["height"])) > 2 * edge,
            "Check frame height/edge",
        )
        require(number(g["post_span_m"]) > 2 * edge, "Check frame span/edge")
        gates[name] = g
    require(gates, "No candidates")
    laps = []
    for label, path, lo, hi in inputs:
        require(
            np.isfinite([lo, hi]).all()
            and lo < hi
            and path[0, 0] < hi
            and path[-1, 0] > lo,
            "Window outside trajectory",
        )
        lap = crossings(path, meta, lo, hi, max_gap, max_speed, edge, cosine)
        lap["clip"] = label
        lap["coverage"] = [float(max(lo, path[0, 0])), float(min(hi, path[-1, 0]))]
        laps.append(lap)
    # A pose gap can hide one direction while a neighbouring shaft attracts
    # spurious, apparently clean hits in the other. Never promote gap hits.
    for name, g in gates.items():
        if abs(g["normal_axis"][1]) < 0.99:
            continue
        by_lap = [[e for e in lap["events"] if e["id"] == name] for lap in laps]
        clean = Counter()
        gaps = Counter()
        for events in by_lap:
            clean.update({e["sign"] for e in events if not e["flags"]})
            gaps.update({e["sign"] for e in events if e["flags"] == ["gap"]})
        for events in by_lap:
            for e in events:
                sign = e["sign"]
                if (
                    not e["flags"]
                    and clean[-sign] == 0
                    and gaps[-sign] >= max(2, min_laps, clean[sign])
                ):
                    e["flags"].append("opposite_gap_conflict")
    selected = consensus(laps, min_laps)
    for i, r in enumerate(selected):
        g = gates[r["id"]]
        r["order"] = i + 1
        r["center"] = g["center"]
        if "up" in g:
            r["up"] = g["up"]
        r["normal"] = (vec(g["normal_axis"]) * r["sign"]).tolist()
        if r["votes"] == 1:
            r["flags"].append("single_observation")
    return dict(
        status="review_required" if selected else "no_consensus",
        passes=selected,
        laps=laps,
        candidate_count=len(gates),
        thresholds=dict(
            min_laps=min_laps,
            max_gap=max_gap,
            max_speed=max_speed,
            edge=edge,
            min_cosine=cosine,
        ),
        unmatched=sorted(set(gates) - {r["id"] for r in selected}),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--path", type=Path, help="Single chronological flight CSV")
    source.add_argument(
        "--lap",
        action="append",
        nargs=3,
        metavar=("CSV", "START", "END"),
        help="Repeat for laps with a common timing origin (seconds)",
    )
    parser.add_argument("--min-laps", type=int)
    parser.add_argument("--max-gap", type=float, default=0.16)
    parser.add_argument("--max-speed", type=float, default=40.0)
    parser.add_argument("--edge", type=float, default=0.18)
    parser.add_argument("--min-cosine", type=float, default=0.6)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    meta = json.loads(a.candidates.read_text(encoding="utf-8-sig"))
    inputs = []
    if a.path:
        path = path_csv(a.path)
        inputs.append((a.path.name, path, path[0, 0], path[-1, 0]))
    else:
        used = defaultdict(list)
        names = {}
        for f, lo, hi in a.lap:
            p = Path(f).resolve()
            require(
                names.setdefault(p.name, p) == p,
                "Give distinct trajectory files unique names for video linking",
            )
            lo, hi = float(lo), float(hi)
            require(
                not any(lo < b and hi > z for z, b in used[p]),
                "Overlapping lap windows for one source",
            )
            used[p].append((lo, hi))
            inputs.append((p.name, path_csv(p), lo, hi))
    report = infer(
        meta,
        inputs,
        min(2, len(inputs)) if a.min_laps is None else a.min_laps,
        a.max_gap,
        a.max_speed,
        a.edge,
        a.min_cosine,
    )
    payload = json.dumps(report, indent=2, allow_nan=False)
    template = Path(__file__).with_name("route.html").read_text(encoding="utf8")
    a.out.mkdir(parents=True)
    (a.out / "route.json").write_text(payload, encoding="utf8")
    with (a.out / "evidence.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "lap",
                "candidate",
                "seconds",
                "sign",
                "margin_m",
                "normal_alignment",
                "flags",
            ]
        )
        for i, lap in enumerate(report["laps"], 1):
            for e in lap["events"]:
                w.writerow(
                    [
                        i,
                        e["id"],
                        e["t"],
                        e["sign"],
                        e["margin"],
                        e["alignment"],
                        " ".join(e["flags"]),
                    ]
                )
    safe = json.dumps(dict(report=report, meta=meta), allow_nan=False).replace(
        "<", r"\u003c"
    )
    (a.out / "index.html").write_text(
        template.replace("/*ROUTE*/null", safe), encoding="utf8"
    )
    print(
        json.dumps(
            dict(
                status=report["status"],
                candidates=report["candidate_count"],
                passes=len(report["passes"]),
                flagged=sum(bool(r["flags"]) for r in report["passes"]),
            )
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, IndexError, OSError, csv.Error) as e:
        print(json.dumps({"error": friendly_error(e)}), file=sys.stderr)
        sys.exit(1)
