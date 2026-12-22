"""Draft axis-aligned room features from a level, calibrated point cloud."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from plan import vertices, aligned, load_calibration
from survey import require


def read(path, calibration, yaw, mirror_z):
    v = vertices(path)
    p = aligned(v, *load_calibration(calibration))
    if mirror_z:
        p[:, 2] *= -1
    a = np.radians(yaw)
    c, s = np.cos(a), np.sin(a)
    p = p @ np.array([[c,0,s],[0,1,0],[-s,0,c]])
    rgb = None
    for fields, scale, bias in [(("f_dc_0","f_dc_1","f_dc_2"),.282095,.5),
                                (("red","green","blue"),1/255,0)]:
        if set(fields) <= set(v.dtype.names):
            rgb = np.column_stack([v[k] for k in fields])*scale+bias
            break
    return p, rgb


def level(p, lo, hi):
    # Count occupied 25 cm footprints instead of raw Gaussian density.
    sub = p[(p[:,1]>=lo)&(p[:,1]<hi)]
    require(len(sub)>0, "empty height search band")
    cells = np.floor(sub/[.25,.04,.25]).astype(int)
    cells -= cells.min(axis=0)
    ix = np.unique(np.ravel_multi_index(cells.T,cells.max(axis=0)+1))
    heights = np.unravel_index(ix,cells.max(axis=0)+1)[1]
    hist = np.bincount(heights)
    i = int(hist.argmax())
    require(hist[i]>=16, "insufficient horizontal support")
    center = (np.floor(sub[:,1].min()/.04)+i+.5)*.04
    y = sub[:,1]
    return dict(y=float(np.median(y[abs(y-center)<.05])), cells=int(hist[i]))


def walls(p, floor, ceiling):
    q = p[(p[:,1]>floor+.18)&(p[:,1]<ceiling-.15)]
    result = []
    for k in [0,2]:
        # Group supported columns into runs. Require height spread within columns.
        if not len(q):
            continue
        x,z,y = q[:,k],q[:,2-k],q[:,1]-floor
        ix,iz,iy = [np.floor(v/step).astype(int) for v,step in [(x,.1),(z,.25),(y,.25)]]
        ix0,iz0 = ix.min(),iz.min()
        size = (int(ix.max()-ix0+1),int(iz.max()-iz0+1),int(iy.max()+1))
        require(np.prod(size)<50000000,"crop the scan to one room")
        grid = np.zeros(size,np.int32)
        np.add.at(grid,(ix-ix0,iz-iz0,iy),1)
        full = (grid>=3).sum(axis=2)>=max(4,int((ceiling-floor)*1.65))
        strength = np.minimum(grid,10).sum(axis=2)
        for a in range(len(full)):
            local = strength[max(0,a-3):a+4]
            full[a] &= strength[a]>=.68*local.max(axis=0)
        for a, row in enumerate(full):
            ids = np.flatnonzero(row)
            for group in np.split(ids,np.where(np.diff(ids)>2)[0]+1):
                if len(group)<8:
                    continue
                lo,hi = (group[0]+iz0)*.25,(group[-1]+iz0+1)*.25
                if hi-lo<2.25:
                    continue
                m = (ix==a+ix0)&(z>=lo)&(z<hi)
                support = int(m.sum())
                surrounding = (abs(x-(a+ix0+.5)*.1)<.35)&(z>=lo)&(z<hi)
                if support < .24*surrounding.sum():
                    continue
                bottom,top = np.percentile(q[m,1],[2,98])
                if top-bottom < .55*(ceiling-floor):
                    continue
                result.append(dict(axis="xz"[k//2],offset=float(np.median(x[m])),
                                   start=float(lo),end=float(hi),low=float(bottom),
                                   high=float(top),columns=len(group),points=support))
    return result


def clusters(points, pitch, minimum, reach=1):
    if not len(points):
        return
    # Use a sparse occupancy map so a few bright points cannot bridge two fixtures.
    keys = np.floor(points[:,[0,2]]/pitch).astype(int)
    unique,idx,counts = np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    remaining = {tuple(k):i for i,k in enumerate(unique) if counts[i]>=minimum}
    order = np.argsort(idx.ravel())
    starts = np.r_[0,counts.cumsum()]
    while remaining:
        key = next(iter(remaining))
        queue, members = [key],[]
        while queue:
            a,b = queue.pop()
            i = remaining.pop((a,b),None)
            if i is None:
                continue
            members.append(order[starts[i]:starts[i+1]])
            queue.extend((a+u,b+v) for u in range(-reach,reach+1)
                         for v in range(-reach,reach+1) if (a+u,b+v) in remaining)
        yield points[np.concatenate(members)]


def blue_frames(p, rgb, ceiling):
    """Find axis-aligned blue rims, requiring independent support on all four sides."""
    if rgb is None:
        return []
    r,g,b = rgb.T
    mask = (abs(p[:,1]-ceiling)<.29)&(b>.58)&(b-r>.19)&(b-g>.10)
    result = []
    for cloud in clusters(p[mask],.09,3,2):
        q = cloud[abs(cloud[:,1]-ceiling)<.09]
        if len(q)<160:
            continue
        xz = q[:,[0,2]]
        lo,hi = np.percentile(xz,[10,90],axis=0)
        w,d = hi-lo
        if min(w,d)<.9 or max(w,d)>8:
            continue
        uv = (xz-lo)/(hi-lo)
        support = []
        for axis in (0,1):
            for edge in (0,1):
                strip = abs(uv[:,axis]-edge)<.18/(hi-lo)[axis]
                bins = np.histogram(uv[strip,1-axis],10,(0,1))[0]
                support.append(int((bins>=2).sum()))
        interior = float(np.mean((abs(uv-.5)<.35).all(axis=1)))
        if min(support)<7 or interior>.12:
            continue
        x,z = (lo+hi)/2
        result.append(dict(kind="blueframe",center=[x,float(np.median(q[:,1])),z],
                           span=[w,float(np.ptp(q[:,1])),d],points=len(q),
                           edge_bins=support,interior_fraction=interior))
    return result


def panel_gap(group, center, dims):
    # A split needs two bright banks with a valley between them.
    ratios = []
    for axis in (0,2):
        offset = (group[:,axis]-center[axis])/dims[axis]
        left,mid,right = np.histogram(offset,[-.45,-.15,.15,.45])[0]
        ratios.append(mid/max(1,min(left,right)) if min(left,right)>=15 else 2)
    return ("x","z")[int(np.argmin(ratios))] if min(ratios)<.52 else None


def fixtures(p, rgb, floor, ceiling):
    y = p[:,1]
    found = []
    def find(kind, mask, pitch, minimum, reach, limits, count):
        for group in clusters(p[mask],pitch,minimum,reach):
            if len(group)<count:
                continue
            lo,hi = np.percentile(group,[3,97],axis=0)
            dims = hi-lo
            w,d = sorted(dims[[0,2]])
            if not (limits[0]<=w<=limits[1] and limits[2]<=d<=limits[3]):
                continue
            center = (lo+hi)/2
            center[1] = np.median(group[:,1])
            found.append(dict(kind=kind,center=center.tolist(),span=dims.tolist(),points=len(group)))
            if kind=="panel":
                found[-1]["gap"]=panel_gap(group,center,dims)
    if rgb is not None:
        r,g,b=rgb.T
        find("panel",(abs(y-ceiling)<.14)&(np.minimum(r,g)>.82)&(b>.73),
             .10,4,2,(.12,.96,.28,1.28),80)
        find("pendant",(y>floor+1.6)&(y<ceiling-.25)&(r>.90)&(g>.72)&(b<r-.14),
             .09,4,1,(.04,.36,.05,.45),45)
        find("seat",(y>floor+.23)&(y<floor+.95)&(r>.62)&(r-g>.34)&(b-g>.12),
             .12,6,2,(.26,1.4,.65,2.7),200)
    # Flat furniture tops: require spatially connected, height-concentrated support.
    band=p[(y>floor+.55)&(y<floor+.93)]
    if len(band):
        cells=np.floor(band[:,[0,2]]/.12).astype(int)
        _,idx=np.unique(cells,axis=0,return_inverse=True)
        idx=idx.ravel()
        n=np.bincount(idx)
        mean=np.bincount(idx,weights=band[:,1])/n
        var=np.bincount(idx,weights=(band[:,1]-mean[idx])**2)/n
        flat=band[(var[idx]<.038**2)&(n[idx]>=5)]
        for group in clusters(flat,.12,5):
            lo,hi=np.percentile(group,[2,98],axis=0)
            w,h=sorted((hi-lo)[[0,2]])
            if .32<w<1.3 and .48<h<2.4 and hi[1]-lo[1]<.13 and len(group)>130:
                found.append(dict(kind="top",center=((lo+hi)/2).tolist(),
                                  span=(hi-lo).tolist(),points=len(group)))
    return found


def bays(vertical, floor):
    """Infer bays only between four or more regularly repeated parallel dividers."""
    result = []
    for axis in "xz":
        rows = sorted([w for w in vertical if w["axis"]==axis and
                       2 <= w["end"]-w["start"] <= 3.5],key=lambda w:w["offset"])
        runs=[]
        for i,u in enumerate(rows):
            for v in rows[i+1:]:
                step=v["offset"]-u["offset"]
                if not 1.4<=step<=2.6:
                    continue
                run=[u]
                for w in rows[i+1:]:
                    if abs(w["offset"]-run[-1]["offset"]-step)>.12:
                        continue
                    if min(u["end"],w["end"])-max(u["start"],w["start"])>=1.8:
                        run.append(w)
                if len(run)>=4:
                    runs.append(run)
        seen=set()
        for run in sorted(runs,key=len,reverse=True):
            for a,b in zip(run,run[1:]):
                if a["offset"] in seen:
                    continue
                seen.add(a["offset"])
                center=[(a["offset"]+b["offset"])/2,floor,
                        (max(a["start"],b["start"])+min(a["end"],b["end"]))/2]
                width=b["offset"]-a["offset"]
                span=[width-.12,.95,1.28]
                if axis=="z":
                    center.reverse()
                    span.reverse()
                result.append(dict(kind="bay",axis=axis,center=center,span=span,
                                   points=0,spacing=width))
    return result



def scan(p, rgb, bounds):
    x0,z0,x1,z1 = bounds
    require(0<x1-x0<=100 and 0<z1-z0<=100, "bounds must cover at most 100 x 100 m")
    x,y,z = p.T
    mask = (x>=x0)&(z>=z0)&(x<x1)&(z<z1)&(y>=-.4)&(y<=9)
    p = p[mask]
    if rgb is not None:
        rgb = rgb[mask]
    f = level(p,-.3,.3)
    h = level(p,f["y"]+2,9)
    candidates = walls(p,f["y"],h["y"])
    kept = []
    for w in sorted(candidates,key=lambda r:-r["points"]):
        if any(w["axis"]==b["axis"] and abs(w["offset"]-b["offset"])<.2
               and min(w["end"],b["end"])-max(w["start"],b["start"])>1
               for b in kept):
            continue
        kept.append(w)
    items = fixtures(p,rgb,f["y"],h["y"])
    for w in kept:
        along = (w["start"]+w["end"])/2
        length = w["end"]-w["start"]
        center = [w["offset"], (w["low"]+w["high"])/2, along]
        span = [.06,w["high"]-w["low"],length]
        if w["axis"]=="z":
            center.reverse()
            span.reverse()
        items.append(dict(kind="wall" if length>=3.5 else "partition",center=center,
                          span=span,points=w["points"]))
    items.extend(bays(kept,f["y"]))
    items.extend(blue_frames(p,rgb,h["y"]))
    for i,obj in enumerate(items):
        obj["id"]=f"Scan-{obj['kind']}-{i+1:03d}"
    return dict(bounds=bounds,floor=f,ceiling=h,vertical=kept,items=items,
                count=len(p),color=rgb is not None),p,rgb


def blocks(result):
    out=[]
    def add(name,center,size,color):
        out.append(dict(id=name,center=np.round(center,4).tolist(),
                        size=np.maximum(.02,np.round(size,4)).tolist(),
                        normal=[0,0,1],color=color))

    for item in result["items"]:
        k,name=item["kind"],item["id"]
        x,y,z=item["center"]
        w,h,d=item["span"]
        if k=="bay":
            width = item["spacing"]
            scale = (width-.12)/2.1
            # Expand relative to the detected aisle without inventing measured furniture.
            from furnish import parts
            for j,(offset,size,color) in enumerate(parts("booth")):
                if item["axis"]=="z":
                    offset = offset[::-1]
                    size = size[::-1]
                add(name+"-"+str(j),np.array([x,y,z])+np.array(offset)*scale,
                    np.array(size)*scale,color)
        elif k=="blueframe":
            # Keep the collision ceiling intact. Approximate the reveal below it.
            y=result["ceiling"]["y"]
            add(name+"-back",[x,y-.012,z],[w-.12,.024,d-.12],"slate")
            for sign,side in ((-1,"a"),(1,"b")):
                for inset,tone,thick in ((0,"blue",.12),(.08,"lightblue",.04)):
                    label=name+"-"+tone+"-"+side
                    add(label+"x",[x+sign*(w/2-inset),y-.052,z],
                        [thick,.056,d-2*inset+thick],tone)
                    add(label+"z",[x,y-.052,z+sign*(d/2-inset)],
                        [w-2*inset-thick,.056,thick],tone)
        elif k=="panel":
            y=min(y,result["ceiling"]["y"])-.044
            add(name+"-base",[x,y+.023,z],[w+.08,.046,d+.08],"slate")
            if item.get("gap"):
                split=item["gap"]=="x"
                for sign,side in ((-1,"a"),(1,"b")):
                    add(name+"-"+side,[x+sign*w*.31*split,y-.014,z+sign*d*.31*(not split)],
                        [w*.38 if split else w,.028,d if split else d*.38],"white")
            else:
                add(name,[x,y-.014,z],[w,.028,d],"white")
        elif k=="pendant":
            length=max(.02,result["ceiling"]["y"]-y)
            add(name+"-wire",[x,y+length/2,z],[.02,length,.02],"black")
            add(name,[x,y,z],[w,.13,d],"gold")
        elif k in ("wall","partition"):
            add(name,[x,y,z],[w,h,d],"steel" if k=="wall" else "slate")
        else:
            bottom=result["floor"]["y"]
            if k=="seat":
                add(name,[x,(bottom+y)/2,z],[w,y-bottom,d],"redpink")
            else:
                add(name,[x,y,z],[w,.05,d],"ochre")
                add(name+"-leg",[x,(bottom+y)/2,z],[.08,y-bottom,.08],"steel")
    return out


def export(out,result,p,rgb):
    x0,z0,x1,z1=result["bounds"]
    floor,h=result["floor"]["y"],result["ceiling"]["y"]
    x,y,z=p.T
    width=1440
    scale=width/(x1-x0)
    height=max(1,round((z1-z0)*scale))
    require(height<=6000,"use less elongated bounds")
    colors=np.clip(rgb*255,0,255).astype(np.uint8) if rgb is not None else np.full(p.shape,190,np.uint8)
    out.mkdir(parents=True,exist_ok=False)
    for label,mask in [("floor",abs(y-floor)<.08),("room",(y>floor+.16)&(y<h-.2)),
                       ("ceiling",abs(y-h)<.14)]:
        im=np.full((height,width,3),[9,19,30],np.uint8)
        u=((x[mask]-x0)*scale).astype(int).clip(0,width-1)
        v=((z1-z[mask])*scale).astype(int).clip(0,height-1)
        im[v,u]=colors[mask]
        Image.fromarray(im).save(out/(label+".png"))
    overview=json.dumps(result,allow_nan=False,indent=2)
    (out/"scan.json").write_text(overview,encoding="utf8")
    (out/"blocks.json").write_text(json.dumps(blocks(result),indent=2),encoding="utf8")
    html=Path(__file__).with_name("indoor_scan.html").read_text(encoding="utf8")
    (out/"index.html").write_text(html.replace("/*SCAN*/",overview.replace("<",r"\u003c")),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model",type=Path)
    parser.add_argument("--calibration",type=Path,required=True)
    parser.add_argument("--yaw",type=float,default=0)
    parser.add_argument("--mirror-z",action="store_true")
    parser.add_argument("--bounds",nargs=4,type=float,required=True,metavar=("X0","Z0","X1","Z1"))
    parser.add_argument("--course",type=Path,help="resolved bare layout in the same frame")
    parser.add_argument("--reference",type=Path,help="optional independent comparison rectangles JSON")
    parser.add_argument("--ids",type=Path,help="reviewed candidate ID list")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    p,rgb=read(args.model,args.calibration,args.yaw,args.mirror_z)
    result,p,rgb=scan(p,rgb,args.bounds)
    result.update(yaw=args.yaw,mirror_z=args.mirror_z,calibration=load_calibration(args.calibration))
    if args.reference:
        from survey import vec
        result["reference"]=[dict(center=vec(o["center"]).tolist(),span=vec(o["span"]).tolist())
                             for o in json.loads(args.reference.read_bytes())]
    require(not args.ids or args.course, "--ids requires --course")
    if args.course:
        from layout import build
        course=json.loads(args.course.read_bytes())
        ids=[i["id"] for i in result["items"]]
        selected=json.loads(args.ids.read_bytes()) if args.ids else ids
        require(isinstance(selected,list) and set(selected)<=set(ids),"unknown candidate")
        proposed=blocks(dict(result,items=[i for i in result["items"] if i["id"] in selected]))
        used={b["id"] for key in ("blocks","beams","gates","flags") for b in course.get(key,[])}
        require(not any(b["id"] in used for b in proposed),"duplicate part")
        course.setdefault("blocks",[]).extend(proposed)
        build(course)
    export(args.out,result,p,rgb)
    if args.course:
        rules=dict(decor=[dict(name=k,prefixes=["Scan-"+k+"-"],margin_m=.4,
                               overhead=k in ("panel","pendant","blueframe"))
                          for k in sorted({i["kind"] for i in result["items"] if i["id"] in selected})])
        for label,value in [("course",course),("review",rules)]:
            (args.out/(label+".json")).write_text(json.dumps(value,indent=2),encoding="utf8")
    print(result["count"],result["floor"],result["ceiling"],len(result["items"]))
