"""Host-side organic geometry: smooth implicit fields, adaptive QEM, surface anchors and swept meshes.

Runs outside Blender so Python dependencies do not contaminate Blender's interpreter.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from skimage.measure import marching_cubes
from .spec import AssetSpec

def unit(v):
    n=np.linalg.norm(v)
    if not np.isfinite(n) or n<1e-10: raise ValueError("zero or invalid direction")
    return np.asarray(v)/n

def rotation(degrees):
    a,b,c=np.radians(degrees)
    ca,sa,cb,sb,cc,sc=np.cos(a),np.sin(a),np.cos(b),np.sin(b),np.cos(c),np.sin(c)
    return np.array([[cc*cb,cc*sb*sa-sc*ca,cc*sb*ca+sc*sa],
                     [sc*cb,sc*sb*sa+cc*ca,sc*sb*ca-cc*sa],[-sb,cb*sa,cb*ca]])

def rgb(hexcode):
    s=np.array([int(hexcode[i:i+2],16)/255 for i in (1,3,5)])
    return np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4)

def smooth_min(a,b,k):
    h=np.clip(.5+.5*(b-a)/k,0,1)
    return b*(1-h)+a*h-k*h*(1-h),h

class Field:
    def __init__(self,surface):
        self.spec=surface
        self.lobes=[self.lobe(x) for x in surface.get("lobes",[])]
        self.cutters=[(self.lobe(x),x["blend"]) for x in surface.get("cutters",[])]
        self.paint=[(np.array(x["center"]),np.array(x["radii"]),rgb(x["color"]),x["strength"]) for x in surface.get("paint",[])]
        self.loft=surface.get("loft")
        if self.loft:
            self.levels=np.asarray(self.loft["levels"],dtype=float)
            z,rx,ry,cx,cy=self.levels[:,0],self.levels[:,1],self.levels[:,2],self.levels[:,3],self.levels[:,4]
            amp=self.loft["amplitude"]
            self.lo=np.array([min(cx-rx*(1+amp)),min(cy-ry*(1+amp)),z[0]])-.035
            self.hi=np.array([max(cx+rx*(1+amp)),max(cy+ry*(1+amp)),z[-1]])+.035
            return
        # Conservative world bounds plus accumulation of blend expansion and grid padding.
        centers=np.array([x[0] for x in self.lobes])
        ext=np.array([np.abs(x[3])@x[1] for x in self.lobes])
        margin=surface["blend"]*max(1,len(self.lobes))*.5+.025
        self.lo=np.min(centers-ext,axis=0)-margin
        self.hi=np.max(centers+ext,axis=0)+margin
    @staticmethod
    def lobe(x):
        return (np.array(x["center"]),np.array(x["radii"]),x["power"],rotation(x["rotation"]),rgb(x["color"]))
    @staticmethod
    def distance(p,lobe):
        center,radii,power,rot,_=lobe
        q=np.abs(((p-center)@rot)/radii)
        return (np.sum(q**power,axis=-1)**(1/power)-1)*min(radii)
    def loft_field(self,p):
        z=p[...,2]; levels=self.levels; zs=levels[:,0]
        rx,ry,cx,cy=[np.interp(z,zs,levels[:,i]) for i in range(1,5)]
        x=(p[...,0]-cx)/rx; y=(p[...,1]-cy)/ry
        theta=np.arctan2(y,x)
        # Per-level gather lets cloth bunch near bindings and relax between them.
        a=self.loft["amplitude"]*np.interp(z,zs,levels[:,5]); n=self.loft["folds"]; twist=self.loft["twist"]
        # Circumferential gathered folds with a gentle nonuniform longitudinal drift.
        wave=(.72*np.cos(n*theta+twist*z)+.28*np.cos((n+3)*theta-1.7*twist*z))
        radius=1+a*wave if n else 1
        side=(np.hypot(x,y)-radius)*np.minimum(rx,ry)
        return np.maximum(side,np.maximum(zs[0]-z,z-zs[-1]))
    def evaluate(self,p,colors=False):
        p=np.asarray(p)
        d=self.loft_field(p) if self.loft else None
        c=np.broadcast_to(rgb(self.spec["material"]["color"]),(*d.shape,3)).copy() if colors and d is not None else None
        k=self.spec["blend"]
        for center,radii,power,rot,col in self.lobes:
            q=np.abs(((p-center)@rot)/radii)
            v=(np.sum(q**power,axis=-1)**(1/power)-1)*min(radii)
            if d is None:
                d=v
                if colors: c=np.broadcast_to(col,(*v.shape,3)).copy()
            else:
                d,h=smooth_min(d,v,k)
                if colors: c=c*h[...,None]+col*(1-h[...,None])
        for cutter,blend in self.cutters:
            # max(base,-cutter), with smooth blending. Color tracks cut surface.
            neg,h=smooth_min(-d,self.distance(p,cutter),blend)
            d=-neg
            if colors: c=c*h[...,None]+cutter[-1]*(1-h[...,None])
        if colors:
            for center,radii,col,strength in self.paint:
                weight=np.exp(-.5*np.sum(((p-center)/radii)**2,axis=-1))*strength
                c=c*(1-weight[...,None])+col*weight[...,None]
        return (d,c) if colors else d
    def radial_many(self,center,z,angle,offset):
        z,angle,offset=np.broadcast_arrays(z,angle,offset)
        shape=z.shape; z=z.ravel(); angle=angle.ravel(); offset=offset.ravel()
        directions=np.column_stack([np.cos(angle),np.sin(angle),np.zeros_like(angle)])
        origins=np.column_stack([np.full_like(z,center[0]),np.full_like(z,center[1]),z])
        extent=float(np.linalg.norm(self.hi-self.lo))*2
        radii=np.linspace(0,extent,257)
        results=[]
        for i in range(0,len(z),96):
            o=origins[i:i+96]; v=directions[i:i+96]
            if np.any(self.evaluate(o)>=0): raise ValueError("wrap origin outside target")
            values=self.evaluate(o[:,None,:]+radii[None,:,None]*v[:,None,:])
            hits=values>=0
            if not np.all(hits.any(axis=1)): raise ValueError("wrap ray failed to exit target")
            j=np.argmax(hits,axis=1); a=radii[j-1].copy(); b=radii[j].copy()
            for _ in range(18):
                mid=(a+b)/2
                inside=self.evaluate(o+mid[:,None]*v)<0
                a=np.where(inside,mid,a); b=np.where(inside,b,mid)
            results.append(o+((a+b)/2+offset[i:i+96])[:,None]*v)
        return np.vstack(results).reshape((*shape,3))
    def radial(self,center,z,angle,offset):
        return self.radial_many(center,z,angle,offset)
    def project(self,xz,side,offset):
        x,z=xz
        y=np.linspace(self.lo[1],self.hi[1],2049)
        p=np.column_stack([np.full_like(y,x),y,np.full_like(y,z)])
        f=self.evaluate(p); inside=np.flatnonzero(f<=0)
        if not len(inside): raise ValueError(f"surface anchor misses {self.spec['name']} at {xz}")
        i=int(inside[0] if side=="front" else inside[-1]); j=i-1 if side=="front" else i+1
        if not 0<=j<len(y): raise ValueError("projection intersects sampling boundary")
        yy=y[i]+(y[j]-y[i])*(-f[i])/(f[j]-f[i])
        p=np.array([x,yy,z]); eps=max(1e-6,max(self.hi-self.lo)*1e-5)
        n=unit(np.array([(self.evaluate(p+v*eps)-self.evaluate(p-v*eps))/(2*eps) for v in np.eye(3)]))
        return p+n*offset,n

def mesh_from(v,f):
    m=trimesh.Trimesh(vertices=v,faces=f,process=True)
    m.fix_normals()
    return m

def decimate(mesh,budget):
    if len(mesh.faces)<=budget: return mesh
    # VTK quadric decimation avoids a Blender dependency; validate after reduction.
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
    points=vtk.vtkPoints(); points.SetData(numpy_to_vtk(np.ascontiguousarray(mesh.vertices),deep=True))
    p=vtk.vtkPolyData(); p.SetPoints(points)
    connectivity=np.ascontiguousarray(mesh.faces,dtype=np.int64).ravel()
    offsets=np.arange(0,len(connectivity)+1,3,dtype=np.int64)
    cells=vtk.vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(offsets,deep=True),numpy_to_vtkIdTypeArray(connectivity,deep=True)); p.SetPolys(cells)
    d=vtk.vtkQuadricDecimation(); d.SetInputData(p); d.SetTargetReduction(1-budget/len(mesh.faces)); d.VolumePreservationOn(); d.Update()
    q=d.GetOutput()
    v=vtk_to_numpy(q.GetPoints().GetData()).copy()
    polys=q.GetPolys()
    if not np.all(np.diff(vtk_to_numpy(polys.GetOffsetsArray()))==3):
        raise ValueError("decimator returned non-triangle faces")
    f=vtk_to_numpy(polys.GetConnectivityArray()).reshape(-1,3).copy()
    return mesh_from(v,f)

def implicit(field,resolution,budget):
    lo,hi=field.lo,field.hi; span=hi-lo
    counts=np.maximum(12,np.ceil(span/max(span)*(resolution-1)).astype(int)+1)
    axes=[np.linspace(lo[i],hi[i],counts[i]) for i in range(3)]
    # Evaluate in x slabs to bound temporary memory on Apple Silicon.
    f=np.empty(tuple(counts),dtype=np.float32)
    for i in range(0,counts[0],8):
        xyz=np.stack(np.meshgrid(axes[0][i:i+8],axes[1],axes[2],indexing="ij"),axis=-1)
        f[i:i+8]=field.evaluate(xyz)
    boundary=np.concatenate([f[0].ravel(),f[-1].ravel(),f[:,0].ravel(),f[:,-1].ravel(),f[:,:,0].ravel(),f[:,:,-1].ravel()])
    if f.min()>=0 or boundary.min()<=0: raise ValueError("implicit surface empty or clipped by grid")
    v,faces,_,_=marching_cubes(f,0,spacing=[a[1]-a[0] for a in axes],allow_degenerate=False)
    original=mesh_from(v+lo,faces)
    mesh=decimate(original,budget)
    # Error samples include edge midpoints, not just vertices.
    sample=np.vstack([mesh.vertices,mesh.vertices[mesh.edges_unique].mean(axis=1)])
    err=float(np.quantile(np.abs(field.evaluate(sample)),.99)/max(span))
    return mesh,{"grid":counts.tolist(),"source_triangles":len(original.faces),"field_residual_p99":err,
                 "residual_note":"normalized approximate implicit field residual, not Hausdorff distance"}

def sphere(center,radii,rot,budget):
    sub=0
    while sub<5 and 20*4**sub<budget: sub+=1
    m=trimesh.creation.icosphere(subdivisions=sub,radius=1)
    m.vertices=(m.vertices*np.array(radii))@rot.T+center
    return decimate(m,budget)

def resolve(point,fields):
    if isinstance(point,dict):
        return fields[point["surface"]].project(point["xz"],point["side"],point["offset"])
    return np.array(point),None

def sweep(spec,fields):
    closed=spec["closed"]
    sides=spec["sides"]; steps=min(spec["steps"],spec["budget"]//(2*sides))
    if steps<4: raise ValueError("sweep triangle budget too small")
    if "wrap" in spec:
        w=spec["wrap"]; field=fields[w["surface"]]
        angles=np.linspace(0,2*np.pi,steps,endpoint=False)
        # A binding has a vertical width and radial thickness. Project every vertex,
        # including the edges of the cross section, at its own height and azimuth.
        theta=np.arange(sides)*2*np.pi/sides
        ca=np.sign(np.cos(theta))*np.abs(np.cos(theta))**spec["profile"]
        sa=np.sign(np.sin(theta))*np.abs(np.sin(theta))**spec["profile"]
        z=w["z"]+w["tilt"]*np.cos(angles[:,None])+ca[None,:]*spec["width"]/2
        offset=w["offset"]+sa[None,:]*spec["depth"]/2
        vertices=field.radial_many(w["center"],z,angles[:,None],offset).reshape(-1,3)
        faces=[]
        for i in range(steps):
            k=(i+1)%steps
            for j in range(sides):
                a=i*sides+j;b=i*sides+(j+1)%sides;c=k*sides+j;d=k*sides+(j+1)%sides
                faces.extend([(a,b,c),(b,d,c)])
        return mesh_from(vertices,faces)
    pts=np.array([resolve(p,fields)[0] for p in spec["points"]],dtype=float)
    if closed and np.linalg.norm(pts[-1]-pts[0])>1e-8: pts=np.vstack([pts,pts[0]])
    distances=np.linalg.norm(np.diff(pts,axis=0),axis=1)
    if np.any(distances<1e-8): raise ValueError("duplicate adjacent sweep points")
    t=np.r_[0,np.cumsum(distances)]; t/=t[-1]
    spline=CubicSpline(t,pts,axis=0,bc_type="periodic" if closed else "natural")
    sides=spec["sides"]; steps=min(spec["steps"],spec["budget"]//(2*sides))
    if steps<4: raise ValueError("sweep triangle budget too small")
    times=np.linspace(0,1,steps,endpoint=not closed); centers=spline(times)
    tangents=[unit(x) for x in spline(times,1)]
    return sweep_mesh(spec,centers,tangents,steps,sides,closed)

def sweep_mesh(spec,centers,tangents,steps,sides,closed):
    # Use projected reference axis and sign continuity, with deterministic fallback at poles.
    frames=[]; previous=None; axis=unit(spec["axis"])
    for tangent in tangents:
        u=axis-tangent*np.dot(axis,tangent)
        if np.linalg.norm(u)<1e-5:
            alternate=previous if previous is not None else np.eye(3)[np.argmin(np.abs(tangent))]
            u=alternate-tangent*np.dot(alternate,tangent)
        u=unit(u)
        if previous is not None and np.dot(u,previous)<0: u=-u
        frames.append((u,unit(np.cross(tangent,u)))); previous=u
    if closed and np.dot(frames[0][0],frames[-1][0])<0:
        raise ValueError("closed sweep frame twist; choose a different reference axis")
    theta=np.arange(sides)*2*np.pi/sides
    ca=np.sign(np.cos(theta))*np.abs(np.cos(theta))**spec["profile"]
    sa=np.sign(np.sin(theta))*np.abs(np.sin(theta))**spec["profile"]
    vertices=np.vstack([p+ca[:,None]*u*spec["width"]/2+sa[:,None]*v*spec["depth"]/2 for p,(u,v) in zip(centers,frames)])
    faces=[]
    for i in range(steps if closed else steps-1):
        k=(i+1)%steps
        for j in range(sides):
            a=i*sides+j;b=i*sides+(j+1)%sides;c=k*sides+j;d=k*sides+(j+1)%sides
            faces.extend([(a,b,c),(b,d,c)])
    if not closed:
        a,b=len(vertices),len(vertices)+1
        vertices=np.vstack([vertices,centers[0],centers[-1]])
        for j in range(sides):
            faces.extend([(a,(j+1)%sides,j),(b,(steps-1)*sides+j,(steps-1)*sides+(j+1)%sides)])
    return mesh_from(vertices,faces)

def stats(mesh):
    return {"vertices":len(mesh.vertices),"triangles":len(mesh.faces),"watertight":bool(mesh.is_watertight),
            "winding_consistent":bool(mesh.is_winding_consistent),"components":int(len(mesh.split(only_watertight=False))),
            "degenerate_faces":int(np.count_nonzero(mesh.area_faces<=max(1e-16,float(mesh.extents.max())**2*1e-12))),
            "finite":bool(np.isfinite(mesh.vertices).all()),"volume":float(mesh.volume)}

def generate_geometry(spec):
    cfg=spec.organic; fields={}; items={}; metrics={}
    for s in cfg["surfaces"]:
        field=Field(s); fields[s["name"]]=field
        mesh,info=implicit(field,cfg["resolution"],s["budget"])
        metrics[s["name"]]=info
        _,colors=field.evaluate(mesh.vertices,colors=True)
        items[s["name"]]=(mesh,s,colors)
    for d in cfg["details"]:
        center,n=resolve(d.get("anchor",d.get("center")),fields)
        rot=rotation(d["rotation"])
        if n is not None:
            up=np.array([0.,0.,1.]); x=np.cross(n,up)
            if np.linalg.norm(x)<1e-5: x=np.cross(n,[0.,1.,0.])
            x=unit(x); z=unit(np.cross(x,n))
            rot=np.column_stack([x,n,z])@rot
        m=sphere(center,d["radii"],rot,d["budget"])
        items[d["name"]]=(m,d,np.broadcast_to(rgb(d["material"]["color"]),(len(m.vertices),3)))
    for s in cfg["sweeps"]:
        m=sweep(s,fields)
        if "wrap" in s:
            w=s["wrap"]; target=fields[w["surface"]]
            # Inspect all ring vertices and edge midpoints before fit; negative means inside.
            samples=np.vstack([m.vertices,m.vertices[m.edges_unique].mean(axis=1)])
            f=target.evaluate(samples)
            frac=float(np.mean(f<-.0005))
            metrics[s["name"]]={"inside_fraction":frac,"max_inside_fraction":w["max_inside_fraction"]}
        items[s["name"]]=(m,s,np.broadcast_to(rgb(s["material"]["color"]),(len(m.vertices),3)))
    lo=np.min([m.bounds[0] for m,_,_ in items.values()],axis=0)
    hi=np.max([m.bounds[1] for m,_,_ in items.values()],axis=0)
    scale=np.asarray(spec.dimensions)/(hi-lo)
    distortion=float(max(scale)/min(scale))
    if distortion>cfg["max_fit_distortion"]: raise ValueError("requested fit would excessively distort the organic shape")
    origin=np.array([(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]])
    report={"passed":True,"defects":[],"objects":{},"fit_distortion":distortion,
            "dimensions":list(spec.dimensions),"limitations":["No exact self-intersection or aesthetic certification.","UVs and portable texture baking are Blender/asset-specific tasks."]}
    for key,(m,s,colors) in items.items():
        m.vertices=(m.vertices-origin)*scale
        data=stats(m); data.update(metrics.get(key,{})); data["material_profile"]=s["material"]["profile"]
        report["objects"][key]=data
        for ok,code in [(data["finite"],"NONFINITE"),(data["watertight"],"NONMANIFOLD"),
                        (data["winding_consistent"] and data["volume"]>0,"WINDING"),
                        (data["components"]==1,"DISCONNECTED"),(data["degenerate_faces"]==0,"DEGENERATE"),
                        (data["triangles"]<=s["budget"],"PART_BUDGET")]:
            if not ok: report["defects"].append({"code":code,"detail":key})
        if "inside_fraction" in data and data["inside_fraction"]>data["max_inside_fraction"]:
            report["defects"].append({"code":"WRAP_PENETRATION","detail":key})
        if "field_residual_p99" in data and data["field_residual_p99"]>s["max_error"]:
            report["defects"].append({"code":"SURFACE_ERROR","detail":key})
    report["triangles"]=sum(d["triangles"] for d in report["objects"].values())
    if report["triangles"]>spec.triangle_budget: report["defects"].append({"code":"TRIANGLE_BUDGET","detail":report["triangles"]})
    report["passed"]=not report["defects"]
    return items,report

def export_glb(items,path):
    scene=trimesh.Scene()
    for name,(m,s,colors) in items.items():
        m.visual=trimesh.visual.ColorVisuals(m,vertex_colors=np.column_stack([np.rint(np.clip(colors,0,1)*255).astype(np.uint8),np.full(len(m.vertices),255,np.uint8)]))
        scene.add_geometry(m,node_name=name,geom_name=name)
    scene.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
    def post(tree):
        tree["materials"]=[]
        for i,mesh in enumerate(tree["meshes"]):
            mat=items[mesh["name"]][1]["material"]
            tree["materials"].append({"name":mesh["name"]+"_material","pbrMetallicRoughness":{
                "baseColorFactor":[1,1,1,1],"roughnessFactor":mat["roughness"],"metallicFactor":mat["metallic"]}})
            if mat.get("emission_strength",0)>0:
                tree["materials"][-1]["emissiveFactor"]=(rgb(mat["emission"])*mat["emission_strength"]).tolist()
            for p in mesh["primitives"]: p["material"]=i
    path.write_bytes(trimesh.exchange.gltf.export_glb(scene,include_normals=True,tree_postprocessor=post))
    loaded=trimesh.load(path,force="scene",process=False)
    if len(loaded.geometry)!=len(items) or sum(len(m.faces) for m in loaded.geometry.values())!=sum(len(m.faces) for m,_,_ in items.values()):
        raise RuntimeError("GLB round-trip topology count mismatch")

def main():
    p=argparse.ArgumentParser();p.add_argument("--spec",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); spec=AssetSpec.parse(json.loads(a.spec.read_text()))
    items,report=generate_geometry(spec)
    if report["passed"]:
        export_glb(items,a.out/"organic_source.glb")
        report["glb_roundtrip"]="pass"
    (a.out/"organic.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
