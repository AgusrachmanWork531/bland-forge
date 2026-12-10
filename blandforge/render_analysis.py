"""Image-to-text metrics. Optional dependencies; no vision LLM required."""
from pathlib import Path

def analyze_png(path):
    import cv2
    import numpy as np
    img=cv2.imread(str(Path(path)),cv2.IMREAD_UNCHANGED)
    if img is None or img.ndim!=3 or img.shape[2]!=4:
        raise ValueError("expected transparent RGBA PNG")
    bgr=img[:,:,:3]; mask=img[:,:,3]>127
    h,w=mask.shape
    if not mask.any():
        return {"valid":False,"reason":"empty foreground"}
    gray=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
    ys,xs=np.where(mask)
    crop=mask[ys.min():ys.max()+1,xs.min():xs.max()+1]
    mirrored=np.flip(crop,axis=1)
    symmetry=float((crop & mirrored).sum()/max(1,(crop | mirrored).sum()))
    edge=cv2.Canny(gray,60,150)
    small=cv2.resize(mask.astype("float32"),(24,24),interpolation=cv2.INTER_AREA)
    hist=cv2.calcHist([bgr],[0,1,2],mask.astype("uint8"),[4,4,4],[0,256]*3).reshape(-1)
    indices=np.argsort(hist)[-4:][::-1]
    colors=[]
    for i in indices:
        if hist[i]<=0: continue
        b,g,r=np.unravel_index(i,(4,4,4))
        colors.append({"rgb":[int(r*64+32),int(g*64+32),int(b*64+32)],"fraction":float(hist[i]/mask.sum())})
    return {"valid":True,"coverage":float(mask.mean()),"touches_frame":bool(mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any()),
            "brightness_mean":float(gray[mask].mean()/255),"contrast_std":float(gray[mask].std()/255),
            "edge_density":float((edge[mask]>0).mean()),"silhouette_symmetry":symmetry,
            "dominant_colors":colors,"silhouette":"\n".join("".join("#" if x>.5 else "." for x in row) for row in small),
            "note":"Metrics are descriptive proxies, not aesthetic scores."}
