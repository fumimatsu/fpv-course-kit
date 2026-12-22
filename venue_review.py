"""Optional design-intent checks on encoded geometry, independent of race scoring."""
import numpy as np

from survey import number, require
from layout import check_keys

UP = np.array([0., 1., 0.])


def interval(values):
    a, b = map(number, values)
    require(0 <= a < b, "invalid review interval")
    return a, b


def extent(box, axis):
    return float(abs(np.array(box["axes"]) @ axis) @ box["size"]) / 2


def envelope(rule, face, get):
    c = np.array(face["center"])
    right, normal = map(np.array, (face["right"], face["normal"]))
    require(np.allclose(face["up"], UP), "review needs upright plane")
    marks = []
    if "pole" in rule:
        check_keys(rule, (("pole", "side", "range_m", "height_m"), ()), face["id"])
        pole = get(rule["pole"])
        p = np.array(pole["center"])
        require(abs((p-c) @ normal) < .03, "pole off plane")
        require(max(abs(np.array(pole["axes"]) @ UP)) > .9999, "pole not upright")
        x = float((p-c) @ right)
        h = extent(pole, UP)
        require(h > extent(pole, right), "expected vertical pole")
        base = p[1]-h
        marks.append([x, base-c[1], x, base+2*h-c[1]])
        require(rule["side"] in ("left", "right"), "invalid pole side")
        sign = 1 if rule["side"] == "right" else -1
        near, far = interval(rule["range_m"])
        lo, hi = interval(rule["height_m"])
        left, high = sorted([x+sign*near, x+sign*far])
        bottom, top = base+lo, base+hi
        info = dict(source="pole", side=rule["side"], pole_top_m=base+2*h,
                    wrong_side=bool(sign*x + face["half"][0] > near + 1e-6))
    else:
        check_keys(rule, (("bars", "ceiling", "inset_m", "clearance_m"), ()), face["id"])
        spans = []
        require(isinstance(rule["bars"], list) and rule["bars"], "missing bars")
        for name in rule["bars"]:
            bar = get(name)
            p = np.array(bar["center"])
            require(abs((p-c) @ normal)+extent(bar, normal) < .10, "bar off plane")
            x, w = (p-c) @ right, extent(bar, right)
            y = p[1] + extent(bar, UP)
            spans.append((x-w, x+w, y))
            marks.append([x-w, y-c[1], x+w, y-c[1]])
        spans.sort()
        require(all(b[0] <= a[1]+.025 and abs(a[2]-b[2]) < .025
                    for a,b in zip(spans,spans[1:])), "disconnected top bars")
        inset, gap = number(rule["inset_m"]), number(rule["clearance_m"])
        require(min(inset, gap) >= 0, "negative clearance")
        left, high = spans[0][0]+inset, max(b[1] for b in spans)-inset
        bottom = max(b[2] for b in spans)+gap
        ceiling = get(rule["ceiling"])
        axes = np.array(ceiling["axes"])
        require(max(abs(axes @ UP)) > .99999, "expected flat ceiling")
        top = ceiling["center"][1]-extent(ceiling, UP)
        for x in (left, high):
            delta = c+right*x-ceiling["center"]
            delta[1] = 0
            require(np.all(abs(axes @ delta) <= np.array(ceiling["size"])/2+.001),
                    "ceiling not above passage")
        marks.append([left, top-c[1], high, top-c[1]])
        info = dict(source="over", bar_top_m=bottom-gap)
    require(top > bottom and high > left, "empty target")
    low, upper = bottom-c[1], top-c[1]
    w, h = face["half"]
    misses = [max(0., -w-left), max(0., high-w), max(0., -h-low), max(0., upper-h)]
    area = max(0., min(w,high)-max(-w,left))*max(0., min(h,upper)-max(-h,low))
    issues = []
    if max(misses) > 1e-6:
        issues.append("miss")
    if info.get("wrong_side"):
        issues.append("wrong_side")
    return dict(**info, marks=marks, outline=[[left,low],[high,low],[high,upper],[left,upper]],
                required_y_m=[bottom,top], actual_y_m=[c[1]-h,c[1]+h],
                shortfall_m=misses, missed_fraction=max(0.,1-area/((high-left)*(upper-low))),
                outside_fraction=max(0.,1-area/(4*w*h)), issues=issues,
                status="review" if issues else "covered")


def furnishings(scene, groups, path, radius):
    """Minimize distance to each oriented box along piecewise linear segments."""
    results = []
    for group in groups:
        check_keys(group, (("name","prefixes","margin_m"), ("overhead",)), "decor")
        prefixes = group["prefixes"]
        require(isinstance(prefixes,list) and prefixes and
                all(isinstance(s,str) and s for s in prefixes), "need part prefixes")
        parts = [b for b in scene["boxes"] if b["id"].startswith(tuple(prefixes))]
        margin = number(group["margin_m"])
        require(margin >= 0 and type(group.get("overhead",False)) is bool, "bad decor option")
        row = dict(name=group["name"], count=len(parts), status="missing" if not parts else "unchecked")
        results.append(row)
        for b in parts:
            if group.get("overhead"):
                b["overhead"] = True
            if path is None:
                continue
            local = (path[:,1:]-b["center"]) @ np.array(b["axes"]).T
            half = np.array(b["size"])/2
            def distance(points):
                return np.linalg.norm(np.maximum(abs(points)-half, 0), axis=1)

            # Segment AABB lower bound. Distance to a convex box is convex in time.
            start, end = local[:-1], local[1:]
            lower = distance(np.maximum(np.minimum(start,end), -np.maximum(start,end)).clip(min=0))
            best = row.get("clearance_m",np.inf) + radius
            ids = np.flatnonzero(lower <= min(best, distance(local).min()) + 1e-10)
            if not len(ids):
                continue
            origin = start[ids]
            delta = end[ids]-origin
            lo, hi = np.zeros(len(ids)), np.ones(len(ids))
            for _ in range(36):
                a, b1 = (2*lo+hi)/3, (lo+2*hi)/3
                left = distance(origin+a[:,None]*delta) <= distance(origin+b1[:,None]*delta)
                lo, hi = np.where(left,lo,a), np.where(left,b1,hi)
            fraction = (lo+hi)/2
            dist = distance(origin+fraction[:,None]*delta)
            k = int(dist.argmin())
            i = ids[k]
            when = path[i,0]+fraction[k]*(path[i+1,0]-path[i,0])
            clearance = float(dist[k]-radius)
            if clearance < row.get("clearance_m",np.inf):
                row.update(clearance_m=clearance, part=b["id"], t=float(when),
                           status="review" if clearance < margin else "ok")
    return results


def review(scene, spec, path, radius):
    check_keys(spec, ((), ("passes","decor")), "review")
    def get(name):
        matches = [b for b in scene["boxes"] if b["id"] == name]
        require(len(matches)==1, f"missing or ambiguous part: {name}")
        return matches[0]

    report = scene["report"]
    rules = spec.get("passes",{})
    require(isinstance(rules,dict) and set(rules) <= {f["id"] for f in scene["faces"]},
            "unknown review gate")
    for row, f in zip(report["timing_checks"],scene["faces"],strict=True):
        if f["id"] in rules:
            require(row["status"]=="unchecked", "review would replace an existing contour")
            row.update(envelope(rules[f["id"]], f, get))
            row["crossings"] = [e for e in report["events"] if e["id"]==f["id"]]
            if path is not None and (len(row["crossings"]) != report["expected"].count(f["id"])
                                     or any(not e["forward"] for e in row["crossings"])):
                row["issues"].append("route")
                row["status"] = "review"
    report["decor"] = furnishings(scene,spec.get("decor",[]),path,radius)
