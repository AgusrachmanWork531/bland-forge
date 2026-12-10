"""Blender-only subprocess. All output is confined to a fresh run directory."""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from blandforge.spec import AssetSpec
from blandforge.design import generate
from blandforge.spatial import inspect_plan, silhouette

def write_json(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf-8")

def material(color,metal,rough):
    key=f"{color}_{metal}_{rough}"
    m=bpy.data.materials.get(key)
    if m is None:
        m=bpy.data.materials.new(key)
        def linear(c):
            return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
        rgb=tuple(linear(int(color[i:i+2],16)/255) for i in (1,3,5))
        m.diffuse_color=(*rgb,1)
        m.use_nodes=True
        bs=m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value=(*rgb,1)
        bs.inputs["Metallic"].default_value=metal
        bs.inputs["Roughness"].default_value=rough
    return m

def create_part(p,detail):
    if p.shape=="box":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif p.shape=="sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=p.segments,ring_count=max(6,p.segments//2),radius=.5)
    elif p.shape=="cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=p.segments,radius=.5,depth=1)
    elif p.shape=="cone":
        bpy.ops.mesh.primitive_cone_add(vertices=p.segments,radius1=.5,radius2=.015,depth=1)
    else:
        raise ValueError(p.shape)
    o=bpy.context.object
    o.name=p.name
    # Scale local mesh to exact primitive envelope before rotating.
    # Sphere/cylinder bounds can be smaller at low segment counts.
    native=tuple(o.dimensions)
    o.scale=tuple(p.size[i]/native[i] for i in range(3))
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.location=p.center
    o.rotation_euler=p.rotation
    o.data.materials.append(material(p.color,p.metallic,p.roughness))
    o["semantic_parent"]=p.parent or ""
    if p.bevel>0:
        m=o.modifiers.new("Edge softness","BEVEL")
        m.width=min(p.bevel,min(p.size)*.18)
        m.segments=2 if detail>.55 else 1
        m.limit_method="ANGLE"
    if p.shape in ("sphere","cylinder","cone") and detail>.3:
        for face in o.data.polygons:
            face.use_smooth=(p.shape=="sphere" or abs(face.normal.z)<.99)
    if p.shape=="box":
        if hasattr(o.data,"use_auto_smooth"):
            o.data.use_auto_smooth=True
        m=o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
        m.keep_sharp=True
    # Bake modifiers into mesh so inspection and exported geometry agree.
    for m in list(o.modifiers):
        bpy.context.view_layer.objects.active=o
        bpy.ops.object.modifier_apply(modifier=m.name)
    return o

def import_organic(spec,out):
    source=out/"organic_source.glb"
    evidence=json.loads((out/"organic.json").read_text())
    if not evidence["passed"]: raise RuntimeError("organic geometry did not pass host QA")
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(source)):
        raise RuntimeError("organic GLB import failed")
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    # Imported node names are the stable contract between the host and Blender.
    if {o.name for o in objects}!=set(evidence["objects"]):
        raise RuntimeError("organic object names changed on import")
    for o in objects:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True); bpy.context.view_layer.objects.active=o
        # Make transforms explicit and use a deterministic local unwrap. This is not an atlas.
        bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
        for face in o.data.polygons: face.use_smooth=True
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.015)
        bpy.ops.object.mode_set(mode="OBJECT")
    return objects,evidence

def apply_fabric(objects,spec):
    profiles={x["name"]:x["material"]["profile"] for x in spec.organic["surfaces"]+spec.organic["details"]+spec.organic["sweeps"]}
    for o in objects:
        profile=profiles[o.name]
        if profile not in ("plush","fabric"): continue
        for m in o.data.materials:
            if m is None or not m.use_nodes: continue
            nodes=m.node_tree.nodes; links=m.node_tree.links
            bs=next((n for n in nodes if n.type=="BSDF_PRINCIPLED"),None)
            if bs is None: continue
            if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value=.35 if profile=="plush" else .18
            coord=nodes.new("ShaderNodeTexCoord")
            noise=nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value=125
            noise.inputs["Detail"].default_value=2
            bump=nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value=.22
            bump.inputs["Distance"].default_value=.0006
            links.new(coord.outputs["Generated"],noise.inputs["Vector"])
            links.new(noise.outputs["Fac"],bump.inputs["Height"])
            links.new(bump.outputs["Normal"],bs.inputs["Normal"])
            m["blandforge_profile"]=profile
    bpy.context.preferences.filepaths.save_version=0

def mesh_stats(o):
    mesh=o.data
    mesh.calc_loop_triangles()
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        visited=set(); islands=0
        for v in bm.verts:
            if v in visited: continue
            islands+=1; stack=[v]; visited.add(v)
            while stack:
                n=stack.pop()
                for e in n.link_edges:
                    other=e.other_vert(n)
                    if other not in visited:
                        visited.add(other); stack.append(other)
        return {"name":o.name,"vertices":len(mesh.vertices),"triangles":len(mesh.loop_triangles),
                "nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),
                "degenerate_faces":sum(f.calc_area()<=1e-10 for f in bm.faces),
                "isolated_vertices":sum(not v.link_edges for v in bm.verts),
                "islands":islands,"uv_layers":len(mesh.uv_layers),
                "volume":abs(bm.calc_volume(signed=True)),
                "materials":len(mesh.materials)}
    finally:
        bm.free()

def world_bounds(objects):
    bpy.context.view_layer.update()
    points=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    return [[min(v[i] for v in points) for i in range(3)],
            [max(v[i] for v in points) for i in range(3)]]

def inspect_surface_overlaps(objects,plan):
    """BVH surface intersections, not penetration depth or containment certification."""
    bpy.context.view_layer.update()
    trees={}
    for o in objects:
        vertices=[o.matrix_world@v.co for v in o.data.vertices]
        polygons=[tuple(f.vertices) for f in o.data.polygons]
        trees[o.name]=BVHTree.FromPolygons(vertices,polygons,all_triangles=False)
    pairs=[]
    for i,a in enumerate(objects):
        for b in objects[i+1:]:
            hits=trees[a.name].overlap(trees[b.name])
            if hits:
                related=plan["graph"].get(a.name)==b.name or plan["graph"].get(b.name)==a.name
                pairs.append({"a":a.name,"b":b.name,"intersecting_face_pairs":len(hits),"direct_parent_relation":related})
    return pairs

def visibility_checks(objects,checks,spec):
    """Orthographic vertex-sample visibility using actual mesh BVH.
    Visibility is a deterministic proxy, not pixel-accurate coverage or aesthetic score.
    """
    if not checks: return []
    bpy.context.view_layer.update()
    vertices=[]; faces=[]; owners=[]; by={}
    for o in objects:
        v=[o.matrix_world@p.co for p in o.data.vertices]
        by[o.name]=v
        start=len(vertices); vertices.extend(v)
        for f in o.data.polygons:
            faces.append(tuple(start+i for i in f.vertices)); owners.append(o.name)
    tree=BVHTree.FromPolygons(vertices,faces,all_triangles=False)
    extent=max(spec.dimensions); epsilon=max(extent*1e-5,1e-7)
    directions={"front":Vector((0,-1,0)),"back":Vector((0,1,0)),
                "side":Vector((1,0,0)),"top":Vector((0,0,1)),
                "hero":Vector((2,-3,1.3)).normalized()}
    results=[]
    for check in checks:
        name=check["object"]; direction=directions[check["view"]]
        v=by[name]
        # Even deterministic vertex samples, bounded regardless of mesh density.
        indices=range(0,len(v),max(1,math.ceil(len(v)/192)))
        count=0; visible=0
        for i in indices:
            p=v[i]; count+=1
            origin=p+direction*extent*4
            hit,normal,face,distance=tree.ray_cast(origin,-direction,extent*4+epsilon)
            if hit is not None and owners[face]==name and (hit-p).length<=epsilon*5:
                visible+=1
        fraction=visible/max(1,count)
        results.append({**check,"sample_count":count,"visible_fraction":fraction,
                        "passed":fraction>=check["min_visible_fraction"]})
    return results

def qa(objects,spec,plan):
    stats=[mesh_stats(o) for o in objects]
    low,high=world_bounds(objects)
    actual=[high[i]-low[i] for i in range(3)]
    total=sum(s["triangles"] for s in stats)
    defects=[]
    def gate(condition,code,detail):
        if not condition: defects.append({"code":code,"detail":detail})
    gate(total<=spec.triangle_budget,"TRIANGLE_BUDGET",f"{total}>{spec.triangle_budget}")
    gate(all(abs(actual[i]-spec.dimensions[i])<=max(.015,spec.dimensions[i]*.06) for i in range(3)),"ENVELOPE",actual)
    gate(abs(low[2])<=max(.015,spec.dimensions[2]*.06),"GROUND",low[2])
    for s in stats:
        gate(s["nonmanifold_edges"]==0,"NONMANIFOLD",s["name"])
        gate(s["degenerate_faces"]==0,"DEGENERATE",s["name"])
        gate(s["isolated_vertices"]==0 and s["islands"]==1,"CONNECTIVITY",s["name"])
        gate(s["uv_layers"]>0 and s["materials"]>0,"UV_MATERIAL",s["name"])
    gate(not plan["contact_warnings"],"AABB_CONTACT",plan["contact_warnings"])
    return {"passed":not defects,"defects":defects,"triangles":total,"objects":stats,
            "bounds":[low,high],"dimensions":actual,"plan":plan,
            "surface_overlaps":inspect_surface_overlaps(objects,plan),
            "limitations":["Component contact is conservative AABB, not exact mesh intersection.",
                           "UV existence is checked; overlap and texture quality are not certified.",
                           "No visual aesthetics or Roblox Studio certification."]}

def camera_at(scene,target,location,scale):
    bpy.ops.object.camera_add(location=location)
    camera=bpy.context.object
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type="ORTHO"
    camera.data.ortho_scale=scale
    scene.camera=camera
    return camera

def fit_camera_to_asset(camera,objects,padding=1.25):
    """Fit actual projected bounds, preserving orthographic orientation."""
    bpy.context.view_layer.update()
    inverse=camera.matrix_world.inverted()
    points=[inverse@(o.matrix_world@v.co) for o in objects for v in o.data.vertices]
    left,right=min(p.x for p in points),max(p.x for p in points)
    bottom,top=min(p.y for p in points),max(p.y for p in points)
    local_center=Vector(((left+right)/2,(bottom+top)/2,0))
    camera.location+=camera.matrix_world.to_quaternion()@local_center
    camera.data.ortho_scale=max(right-left,top-bottom)*padding

def render_views(objects,spec,out):
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version>=(4,2,0) else "BLENDER_EEVEE"
    scene.render.resolution_x=scene.render.resolution_y=spec.resolution
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.film_transparent=True
    if spec.organic is not None:
        scene.view_settings.view_transform="AgX"
        profile=spec.organic["render_profile"]
        scene.view_settings.exposure={"legacy":-1.35,"neutral":0.65,"character":0.4,"studio":-0.65}[profile]
        scene.view_settings.gamma=1.0
    if scene.world is None: scene.world=bpy.data.worlds.new("World")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.35,.35,.35,1); bg.inputs[1].default_value=.5
    d=max(spec.dimensions); target=(0,0,spec.dimensions[2]/2)
    lights=[((d,-d,2*d),350*d*d,1.4*d),((-d,-d,d),160*d*d,d),((0,d,2*d),220*d*d,d)]
    if spec.organic is not None and spec.organic["render_profile"] in ("neutral","character"):
        lights=[((d,-2*d,1.3*d),440*d*d,1.6*d),((-d,-1.4*d,.65*d),280*d*d,1.3*d),
                ((0,1.5*d,1.4*d),340*d*d,1.6*d),((0,-.4*d,-.4*d),80*d*d,d)]
    for xyz,power,size in lights:
        bpy.ops.object.light_add(type="AREA",location=xyz)
        light=bpy.context.object
        light.data.energy=power; light.data.shape="DISK"; light.data.size=size
        light.rotation_euler=(Vector(target)-light.location).to_track_quat("-Z","Y").to_euler()
    views={"hero":(2*d,-3*d,1.8*d),"front":(0,-3*d,target[2]),"side":(3*d,0,target[2]),"back":(0,3*d,target[2]),"top":(0,0,3*d)}
    for name,pos in views.items():
        camera=camera_at(scene,target,pos,1.30*math.sqrt(sum(x*x for x in spec.dimensions)))
        if spec.organic is not None: fit_camera_to_asset(camera,objects)
        scene.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)
        scene.camera=None
        bpy.data.objects.remove(camera,do_unlink=True)

def export(objects,out):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects: o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"asset.blend"))
    result=bpy.ops.export_scene.fbx(filepath=str(out/"asset.fbx"),use_selection=True,axis_forward="-Z",axis_up="Y",add_leaf_bones=False)
    if "FINISHED" not in result: raise RuntimeError("FBX export failed")
    result=bpy.ops.export_scene.gltf(filepath=str(out/"asset.glb"),export_format="GLB",use_selection=True)
    if "FINISHED" not in result: raise RuntimeError("GLB export failed")
    for name in ("asset.blend","asset.fbx","asset.glb"):
        if not (out/name).is_file() or (out/name).stat().st_size==0: raise RuntimeError(f"missing {name}")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--spec",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out=args.out.resolve()
    spec=AssetSpec.parse(json.loads(args.spec.read_text()))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    if spec.organic is not None:
        objects,evidence=import_organic(spec,out)
        cfg=spec.organic
        plan={"graph":{x["name"]:x.get("anchor",{}).get("surface") for x in cfg["surfaces"]+cfg["details"]+cfg["sweeps"]},
              "contact_warnings":[],"method":"host implicit projection; unanchored contact not certified"}
        report=qa(objects,spec,plan)
        report["organic"]=evidence
        report["visibility_checks"]=visibility_checks(objects,cfg["visibility_checks"],spec)
        for check in report["visibility_checks"]:
            if not check["passed"]:
                report["defects"].append({"code":"OCCLUDED_FEATURE","detail":check})
        report["passed"]=not report["defects"]
        report["silhouettes"]={}
        report["limitations"].append("Organic UVs are per-object smart projections; procedural fabric is native BLEND only.")
    else:
        parts=generate(spec)
        plan=inspect_plan(parts,spec.dimensions)
        objects=[create_part(p,spec.detail) for p in parts]
        report=qa(objects,spec,plan)
        report["silhouettes"]={name:silhouette(parts,axes) for name,axes in [("front",(0,2)),("side",(1,2)),("top",(0,1))]}
    write_json(out/"geometry.json",report)
    if not report["passed"]:
        return
    # Save and export before adding presentation-only lights/cameras.
    export(objects,out)
    if spec.organic is not None:
        # Keep portable FBX/GLB materials separate from native procedural fabric.
        apply_fabric(objects,spec)
        bpy.ops.wm.save_as_mainfile(filepath=str(out/"asset.blend"))
    if spec.preview:
        render_views(objects,spec,out)
        if spec.organic is not None and spec.organic["version"]==2:
            # Independent clay pass: same camera and illumination, no materials disguising shape.
            scene=bpy.context.scene
            clay=bpy.data.materials.new("QA clay"); clay.diffuse_color=(.45,.45,.45,1)
            clay.use_nodes=True
            bs=clay.node_tree.nodes.get("Principled BSDF")
            bs.inputs["Base Color"].default_value=(.45,.45,.45,1)
            bs.inputs["Roughness"].default_value=.75
            scene.view_layers[0].material_override=clay
            for name,pos in {"clay_front":(0,-3*max(spec.dimensions),spec.dimensions[2]/2),
                             "clay_hero":(2*max(spec.dimensions),-3*max(spec.dimensions),1.8*max(spec.dimensions))}.items():
                camera=camera_at(scene,(0,0,spec.dimensions[2]/2),pos,max(spec.dimensions)*1.3)
                fit_camera_to_asset(camera,objects)
                scene.render.filepath=str(out/(name+".png"))
                bpy.ops.render.render(write_still=True)
                scene.camera=None; bpy.data.objects.remove(camera,do_unlink=True)
            scene.view_layers[0].material_override=None

if __name__=="__main__":
    main()
