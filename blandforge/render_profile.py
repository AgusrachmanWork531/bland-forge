"""Preview lighting profiles as plain role-tagged data, reviewable and testable without Blender.

'at' and 'size' are factors of the asset's largest dimension; 'power' is additionally scaled by
that dimension squared at render time. 'world' is (grey, strength).

'character' was retuned after the pocong v0.3 build failed its own preview gate at
brightness_mean 0.959 (limit 0.86): an even four-light wash plus bright ambient left a
high-albedo shroud blown out and flat (contrast_std 0.045). It now uses a dominant key, a weak
fill and a rim for silhouette separation. The other profiles keep their previous values.
"""
def _rig(*entries):
    return [{"role":role,"at":at,"power":power,"size":size} for role,at,power,size in entries]

_DEFAULT=_rig(("key",(1,-1,2),350,1.4),("fill",(-1,-1,1),160,1.0),("rim",(0,1,2),220,1.0))
_WIDE=_rig(("key",(1,-2,1.3),440,1.6),("fill",(-1,-1.4,.65),280,1.3),
           ("rim",(0,1.5,1.4),340,1.6),("bounce",(0,-.4,-.4),80,1.0))
_KEY_FILL=_rig(("key",(1.1,-1.8,1.5),210,1.1),("fill",(-1.2,-1.2,.6),38.5,1.2),
               ("rim",(-.3,1.6,1.5),105,1.1),("bounce",(0,-.5,-.5),12.6,1.0))

_PROFILES={
    "legacy":{"exposure":-1.35,"world":(.35,.5),"lights":_DEFAULT},
    "studio":{"exposure":-0.65,"world":(.35,.5),"lights":_DEFAULT},
    "neutral":{"exposure":0.65,"world":(.35,.5),"lights":_WIDE},
    "character":{"exposure":-0.3,"world":(.12,.18),"lights":_KEY_FILL},
}

def render_profile(name):
    if name not in _PROFILES: raise KeyError("unknown render profile: "+str(name))
    p=_PROFILES[name]
    return {"exposure":p["exposure"],"world":p["world"],"lights":[dict(l) for l in p["lights"]]}
