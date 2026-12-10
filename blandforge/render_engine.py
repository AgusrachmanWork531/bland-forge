"""Render engine selection by probed capability rather than a Blender version predicate.

EEVEE Next shipped as BLENDER_EEVEE_NEXT in Blender 4.2-4.4, then replaced BLENDER_EEVEE
from 4.5 onward and the _NEXT identifier was removed. A version comparison therefore names
an enum that does not exist on newer builds; the caller must pass the identifiers the running
build actually reports. Workbench is never selected: it ignores materials and emission.
"""
PREFERRED=("BLENDER_EEVEE_NEXT","BLENDER_EEVEE","CYCLES")

def pick_engine(available):
    for name in PREFERRED:
        if name in available: return name
    raise RuntimeError("no supported render engine; build reports "+(", ".join(sorted(available)) or "none"))
