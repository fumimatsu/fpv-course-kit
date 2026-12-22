"""Create an independent indoor layout draft from explicit venue anchors."""
import argparse
import json
from copy import deepcopy
from pathlib import Path

import numpy as np

from layout import build, check_keys
from survey import number, require, vec


def parts(kind):
    if kind == "broadcast":
        yield (0,.74,0), (2.4,.08,.72), "brown"
        for x in (-.95,.95):
            yield (x,.35,0), (.07,.70,.55), "steel"
        for x in (-.65,0,.65):
            yield (x,.89,0), (.06,.22,.06), "black"
            yield (x,1.15,0), (.54,.35,.06), "black"
            yield (x,1.15,.04), (.49,.30,.02), "cyan"
            yield (x,.80,.24), (.44,.04,.14), "slate"
    elif kind == "booth":
        yield (0,.36,0), (.12,.72,.12), "steel"
        yield (0,.74,0), (.8,.06,1.25), "brown"
        for side in (-1,1):
            yield (.77*side,.21,0), (.53,.42,1.32), "plum"
            yield (.77*side,.46,0), (.53,.08,1.32), "apricot"
            yield (.99*side,.77,0), (.1,.62,1.32), "redpink"
    elif kind == "pendant":
        yield (0,-.24,0), (.02,.48,.02), "steel"
        yield (0,-.51,0), (.15,.08,.15), "gold"
        yield (0,-.61,0), (.11,.12,.11), "white"
    elif kind == "portal":
        for side in (-1,1):
            yield (1.4*side,1.3,0), (.08,2.60,.10), "slate"
            yield (1.35*side,1.3,0), (.02,2.60,.05), "cyan"
        yield (0,2.64,0), (2.88,.08,.10), "slate"
        yield (0,2.59,0), (2.68,.02,.05), "cyan"
    else:
        raise ValueError("unknown furnishing: " + str(kind))


def furnish(data, anchors):
    out = deepcopy(data)
    blocks = out.setdefault("blocks", [])
    rules = []
    names = {o["id"] for k in ("blocks","beams","flags","gates") for o in data.get(k,[])}
    for a in anchors:
        check_keys(a, (("id","kind","origin","yaw_deg"), ("count","step","scale")), "anchor")
        origin = vec(a["origin"])
        n = a.get("count",1)
        scale = number(a.get("scale",1))
        require(type(n) is int and 1 <= n <= 100 and scale > 0, "invalid count or scale")
        step = vec(a["step"]) if n > 1 else np.zeros(3)
        require(n == 1 or np.linalg.norm(step) > 0, "empty repeat step")
        angle = np.radians(number(a["yaw_deg"]))
        front = np.array([np.sin(angle),0,np.cos(angle)])
        basis = np.stack([np.cross([0,1,0],front),[0,1,0],front])
        prefix = "Decor:" + a["id"] + ":"
        require(not any(k.startswith(prefix) for k in names), "duplicate decor group")
        for i in range(n):
            for j,(offset,size,color) in enumerate(parts(a["kind"])):
                center = origin + (step*i + np.array(offset)*scale) @ basis
                name = f"{prefix}{i}:{j}"
                names.add(name)
                blocks.append(dict(id=name, center=center.tolist(), normal=front.tolist(),
                                   size=(np.array(size)*scale).tolist(), color=color))
        rules.append(dict(name=a["id"],prefixes=[prefix],margin_m=.4,
                          overhead=a["kind"]=="pendant"))
    build(out)
    return out, dict(decor=rules)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("course",type=Path)
    p.add_argument("anchors",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    project, review = furnish(json.loads(args.course.read_bytes()),json.loads(args.anchors.read_bytes()))
    args.out.mkdir(parents=True,exist_ok=False)
    for name,value in [("course",project),("review",review)]:
        (args.out/(name+".json")).write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding="utf8")
