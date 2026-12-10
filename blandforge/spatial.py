"""Pure Python design checks and compact orthographic projection."""
from .design import bounds, graph

def separation(a,b):
    al,ah=bounds(a); bl,bh=bounds(b)
    return max(max(al[i]-bh[i],bl[i]-ah[i],0) for i in range(3))

def inspect_plan(parts, dimensions):
    g=graph(parts)
    by={p.name:p for p in parts}
    tol=max(dimensions)*.055
    gaps=[]
    for p in parts:
        if p.parent and p.required_contact:
            distance=separation(p,by[p.parent])
            if distance>tol:
                gaps.append({"part":p.name,"parent":p.parent,"aabb_gap":round(distance,5)})
    boxes=[bounds(p) for p in parts]
    low=[min(b[0][i] for b in boxes) for i in range(3)]
    high=[max(b[1][i] for b in boxes) for i in range(3)]
    return {"graph":g,"parts":len(parts),"bounds":[low,high],"contact_warnings":gaps,
            "method":"conservative AABB; not proof of surface contact"}

def silhouette(parts, axes=(0,2), resolution=24):
    """Fast coarse envelope projection, not a render or exact mesh silhouette."""
    boxes=[bounds(p) for p in parts]
    u,v=axes
    lo=[min(b[0][i] for b in boxes) for i in axes]
    hi=[max(b[1][i] for b in boxes) for i in axes]
    rows=[]
    for y in reversed(range(resolution)):
        py=lo[1]+(y+.5)*(hi[1]-lo[1])/resolution
        row=""
        for x in range(resolution):
            px=lo[0]+(x+.5)*(hi[0]-lo[0])/resolution
            row+="#" if any(a[u]<=px<=b[u] and a[v]<=py<=b[v] for a,b in boxes) else "."
        rows.append(row)
    return "\n".join(rows)
