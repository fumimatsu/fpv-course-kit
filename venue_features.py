"""Fit architectural features in operator-selected, aligned XYZ boxes (metres)."""
import numpy as np
from survey import require


def peak(values, width=.06, minimum=10):
    require(len(values)>=minimum, "insufficient samples for edge")
    counts,edges=np.histogram(values,np.arange(values.min(),values.max()+2*width,width))
    mid=edges[counts.argmax()]+width/2
    support=values[abs(values-mid)<width*1.6]
    require(len(support)>=minimum, "weak edge")
    return float(np.median(support))


def tunnel(p, rgb, floor):
    # Travel axis X. Fit the two uprights independently, then the crossbar.
    q=p[(rgb.min(axis=1)>.48)&(rgb[:,2]>.57)]
    require(len(q)>150,"no bright tunnel")
    hist,edges=np.histogram(q[:,0],np.arange(q[:,0].min(),q[:,0].max()+.1,.05))
    found=[]
    for i in np.argsort(-hist):
        if hist[i]<24:
            break
        x=edges[i]+.025
        if any(abs(x-t["x"])<.45 for t in found):
            continue
        a=q[abs(q[:,0]-x)<.17]
        mid=np.mean(np.percentile(a[:,2],[5,95]))
        below=a[a[:,1]<floor+2.05]
        try:
            l,r=[peak(c,minimum=8) for c in (below[below[:,2]<mid,2],below[below[:,2]>mid,2])]
            top=a[(a[:,2]>l+.22)&(a[:,2]<r-.22)]
            h=peak(top[:,1],minimum=14)
        except ValueError:
            continue
        if r-l<1 or h-floor<1.65:
            continue
        rows=[a[(abs(a[:,2]-z)<.13)&(a[:,1]<h-.1),1] for z in (l,r)]
        coverage=[np.count_nonzero(np.histogram(v,8,(floor,h))[0]) for v in rows]
        bar=top[abs(top[:,1]-h)<.13,2]
        if min(coverage)<4 or len(bar)<2 or np.ptp(bar)<.4*(r-l):
            continue
        found.append(dict(x=float(np.median(a[:,0])),left=l,right=r,top=h,
                          samples=[len(v) for v in rows]+[len(top)]))
    require(len(found)>=3,"need three supported portals")
    found.sort(key=lambda t:t["x"])
    step=np.diff([t["x"] for t in found])
    require(max(abs(step/np.median(step)-1))<.25,"irregular portal spacing; check crop")
    return found


def display(p, floor):
    # View from +X. Look for two vertical edges around a sparse plane.
    x,y,z=p.T
    mid=np.mean(np.percentile(z,[5,95]))
    sides=(y>floor+.35)&(y<floor+2.65)
    l,r=[peak(c,minimum=40) for c in (z[sides&(z<mid)],z[sides&(z>mid)])]
    edge=sides&(np.minimum(abs(z-l),abs(z-r))<.12)
    front=peak(x[edge])
    inside=(z>l+.25)&(z<r-.25)&(abs(x-front)<.14)
    low=peak(y[inside&(y<floor+.7)])
    high=peak(y[inside&(y>floor+1.8)])
    require(r-l>1 and high-low>1 and np.sum(edge)>np.sum(inside&sides),
            "unsupported screen outline")
    return dict(x=front,left=l,right=r,bottom=low,top=high,edge_points=int(edge.sum()))


def booths(p,rgb,bays):
    x,y,z=p.T
    r,g,b=rgb.T
    items=[]
    for bay in sorted(bays,key=lambda v:v["center"][0]):
        if bay["axis"]!="x":
            continue
        cx,f,cz=bay["center"]
        step=bay["spacing"]
        area=(abs(x-cx)<step*.48)&(abs(z-cz)<1.6)
        red=area&(r>.55)&(r-g>.23)&(r-b>.2)&(y>f+.25)&(y<f+1.2)
        warm=area&(r>.65)&(r-g>.17)&(y>f+1.5)&(y<f+2.2)
        if red.sum()<60 or warm.sum()<30:
            continue
        if (red&(y<f+.6)).sum()<10:
            continue
        seat=peak(y[red&(y<f+.6)])
        back=float(np.percentile(y[red],95))
        front=peak(z[warm])
        if back-seat<.18:
            continue
        items.append(dict(x=cx,z=front,spacing=step,seat=seat,back=back,
                          light=float(np.median(y[warm])),red=int(red.sum()),warm=int(warm.sum())))
    require(items,"no supported seating")
    # A pendant behind the front rail may be brighter than the rail.
    # Refit against the shared row only when local colour support exists.
    ref=float(np.median([t["z"] for t in items]))
    for t in items:
        f=bays[0]["center"][1]
        if abs(t["z"]-ref)<.22:
            continue
        front=(abs(x-t["x"])<t["spacing"]*.48)&(abs(z-ref)<.15)
        warm=front&(r>.65)&(r-g>.17)&(y>f+1.5)&(y<f+2.2)
        require(warm.sum()>=10,"ambiguous front rail")
        t.update(z=peak(z[warm]),light=float(np.median(y[warm])),warm=int(warm.sum()))
    return items


def extract(p,rgb,scan,regions):
    require(rgb is not None,"colour required")
    floor=scan["floor"]["y"]
    result={}
    for kind,box in regions.items():
        lo,hi=np.asarray(box,float)
        require(lo.shape==hi.shape==(3,) and np.all(lo<hi),"invalid XYZ box")
        mask=((p>=lo)&(p<=hi)).all(axis=1)
        require(mask.any(),"empty region")
        if kind=="portal":
            result[kind]=tunnel(p[mask],rgb[mask],floor)
        elif kind=="screen":
            result[kind]=display(p[mask],floor)
        elif kind=="booth":
            result[kind]=booths(p[mask],rgb[mask],[i for i in scan["items"] if i["kind"]=="bay"])
            for t in result[kind]:
                lamps=[i for i in scan["items"] if i["kind"]=="pendant"
                       and abs(i["center"][0]-t["x"])<t["spacing"]*.32
                       and .35<t["z"]-i["center"][2]<1.22
                       and floor+1.4<i["center"][1]<scan["ceiling"]["y"]-.25]
                if lamps:
                    light=max(lamps,key=lambda i:i["points"])
                    t.update(pendant=light["center"],ceiling=scan["ceiling"]["y"])
        else:
            raise ValueError("unknown feature "+kind)
    return result


def parts(features, floor):
    """The assembly dimensions below are proxies, not measured material thicknesses."""
    out=[]
    def add(label,center,size,color,normal=(0,0,1)):
        require(min(size)>=.0199,"part too small")
        out.append(dict(id="Fit-"+label,center=np.round(center,5).tolist(),
                        size=np.round(size,5).tolist(),color=color,normal=np.round(normal,6).tolist()))
    portals=features.get("portal",[])
    for i,t in enumerate(portals):
        x,l,r,h=[t[k] for k in ("x","left","right","top")]
        name=f"portal-{i:02d}-"
        for key,z in [("left",l),("right",r)]:
            add(name+key,[x,(floor+h)/2,z],[.045,h-floor,.04],"white")
            if i:
                prev=portals[i-1]
                dx,dz=x-prev["x"],z-prev[key]
                length=np.hypot(dx,dz)
                offset=-.095 if key=="left" else .095
                add(name+key+"Wall",[x-dx/2,(floor+h+.14)/2,z-dz/2+offset],
                    [length+.012,h+.14-floor,.10],"black",[-dz/length,0,dx/length])
        add(name+"top",[x,h,(l+r)/2],[.045,.04,r-l+.04],"white")
        if i:
            add(name+"roof",[x-dx/2,max(h,prev["top"])+.095,(l+r)/2],
                [dx,.09,r-l+.38],"black")
    if "screen" in features:
        t=features["screen"]
        x,l,r,low,h=[t[k] for k in ("x","left","right","bottom","top")]
        add("screen-body",[x-.084,h/2+floor/2,(l+r)/2],[.15,h-floor,r-l+.06],"slate")
        add("screen-face",[x,(low+h)/2,(l+r)/2],[.021,h-low,r-l-.07],"black")
        for i,z in enumerate((l,r)):
            add("screen-side"+str(i),[x,(low+h)/2,z],[.035,h-low,.07],"steel")
        for i,y in enumerate((low,h)):
            add("screen-bar"+str(i),[x+.016,y,(l+r)/2],[.025,.033,r-l],"steel")
    for i,t in enumerate(features.get("booth",[])):
        x,z,w,y,h,lamp=[t[k] for k in ("x","z","spacing","seat","back","light")]
        name=f"booth-{i:02d}-"
        cz=z-.63
        add(name+"table",[x,floor+.71,cz],[w*.36,.055,1.13],"ochre")
        add(name+"leg",[x,floor+.34,cz],[.14,.68,.14],"steel")
        for side,sign in (("L",-1),("R",1)):
            sx=x+sign*w*.36
            add(name+side+"base",[sx,(floor+y-.11)/2,cz],[w*.24,y-.11-floor,1.28],"slate")
            add(name+side+"seat",[sx,y-.055,cz],[w*.24,.11,1.30],"brick")
            add(name+side+"back",[x+sign*w*.46,(h+y)/2,cz],[.11,h-y,1.30],"red")
            add(name+side+"rim",[x+sign*w*.46,h,cz],[.115,.035,1.31],"ochre")
        for offset in ([-.5,.5] if not i else [.5]):
            add(name+("first" if offset<0 else "post"),[x+offset*w,(floor+lamp)/2,z],
                [.045,lamp-floor,.045],"steel")
        if "pendant" in t:
            u,v,wz=t["pendant"]
            add(name+"drop",[u,(v+t["ceiling"])/2,wz],[.02,t["ceiling"]-v,.02],"black")
            add(name+"shade",[u,v+.076,wz],[.23,.09,.23],"gold")
            add(name+"bulb",[u,v,wz],[.13,.10,.13],"white")
        add(name+"rail",[x,lamp+.08,z],[w,.07,.06],"brown")
        add(name+"warm",[x,lamp,z],[w*.90,.04,.045],"gold")
    return out


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    from indoor_scan import read,scan
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("model","calibration","regions","out"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--yaw",type=float,default=0)
    parser.add_argument("--mirror-z",action="store_true")
    parser.add_argument("--bounds",nargs=4,type=float,required=True)
    args=parser.parse_args()
    p,rgb=read(args.model,args.calibration,args.yaw,args.mirror_z)
    result,_,_=scan(p,rgb,args.bounds)
    features=extract(p,rgb,result,json.loads(args.regions.read_bytes()))
    assembly=parts(features,result["floor"]["y"])
    args.out.mkdir(parents=True,exist_ok=False)
    for name,data in [("features",features),("blocks",assembly)]:
        (args.out/(name+".json")).write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf8")
    print(len(assembly),"stock blocks")
