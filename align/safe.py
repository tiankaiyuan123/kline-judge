"""Discard nonfinite chart primitives, never convert a bad coordinate to zero."""
import math
def cleaned(frames):
    missing=0
    for g in frames:
        for key in ['bars','lines','text']:
            if key not in g:continue
            clean=[r for r in g[key] if all(isinstance(z,(float,int)) and math.isfinite(z) for z in r[:4])]
            missing+=len(g[key])-len(clean)
            g[key]=clean
    return frames,missing
