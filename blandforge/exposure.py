"""Bounded, measured exposure adaptation for preview renders.

One fixed exposure constant cannot suit every subject: lighting that reads correctly on a
mid-tone animal blows out a near-white shroud, which is how the pocong v0.3 preview reached
brightness_mean 0.959 against its own 0.86 limit. The preview therefore measures what it
actually rendered, using the same metric the preview gate applies, and searches a bounded
exposure range for a value that honours the brightness band the spec itself declares.

The search never widens a band, never touches geometry or materials, aims just inside the
band rather than at its centre so a pale subject stays pale, and stops at its own bounds.
A subject that cannot be rescued within those bounds still fails the gate.
"""

def brightness_band(preview_checks):
    """Tightest brightness_mean band the spec declares, or None when there is none to honour."""
    bands=[(c["min"],c["max"]) for c in preview_checks if c["metric"]=="brightness_mean"]
    if not bands: return None
    lower=max(b[0] for b in bands); upper=min(b[1] for b in bands)
    return (lower,upper) if lower<upper else None

def solve_exposure(measure,nominal,band,span=3.0,margin=.05,rounds=12):
    """Return (exposure, mode). 'measure' maps an exposure to the (dimmest, brightest) view."""
    lower,upper=band
    low,high=measure(nominal)
    if low>=lower and high<=upper: return nominal,"nominal"
    if high>upper: goal=max(lower,upper-margin); pick=lambda m:m[1]
    else: goal=min(upper,lower+margin); pick=lambda m:m[0]
    lo,hi=nominal-span,nominal+span
    over_lo=pick(measure(lo))>goal
    if over_lo==(pick(measure(hi))>goal):
        # The goal lies outside the searchable range; stop at the nearer bound and say so.
        return (lo if over_lo else hi),"bounded"
    for _ in range(rounds):
        mid=(lo+hi)/2
        if pick(measure(mid))>goal: hi=mid
        else: lo=mid
    return (lo+hi)/2,"adapted"
