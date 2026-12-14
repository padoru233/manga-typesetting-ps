"""Local grayscale operations. Coordinates are native crop pixels, masks are boolean."""
import numpy as np
from check_seams import line_stats


def clone(gray, mask, dx, dy, match=False):
    """Sample (x+dx,y+dy). Match median on a clean one-pixel rim only for plain textures."""
    y, x = np.where(mask)
    h, w = mask.shape
    if not len(x) or min(x+dx)<0 or max(x+dx)>=w or min(y+dy)<0 or max(y+dy)>=h:
        raise ValueError("check donor bounds")
    if mask[y+dy, x+dx].any():
        raise ValueError("donor overlaps gap")
    out = gray.copy()
    offset = 0
    if match:
        rim = np.zeros_like(mask)
        rim[1:] |= mask[:-1]
        rim[:-1] |= mask[1:]
        rim[:, 1:] |= mask[:, :-1]
        rim[:, :-1] |= mask[:, 1:]
        v, u = np.where(rim & ~mask)
        valid = (u+dx>=0) & (u+dx<w) & (v+dy>=0) & (v+dy<h)
        v, u = v[valid], u[valid]
        clean = ~mask[v+dy, u+dx]
        if clean.sum() < 8:
            raise ValueError("insufficient clean rim")
        v, u = v[clean], u[clean]
        offset = np.median(gray[v,u]) - np.median(gray[v+dy,u+dx])
    out[y, x] = np.clip(np.rint(gray[y+dy, x+dx] + float(offset)), 0, 255)
    return out


def bridge(gray, mask, start, end, radius=6):
    """Extend one dark line over an already restored light base, preserving its profile."""
    x0, y0 = start
    x1, y1 = end
    if abs(y1-y0) > abs(x1-x0):
        return bridge(gray.T, mask.T, (y0,x0), (y1,x1), radius).T
    if x0 > x1:
        return bridge(gray, mask, end, start, radius)
    if x1 <= x0 or x0 < 5 or x1+5 >= gray.shape[1]:
        raise ValueError("need five clean samples per side")
    cross = np.arange(-radius, radius+1)

    def sample(x, y, direction):
        if y-radius < 0 or y+radius >= gray.shape[0] or not mask[y,x]:
            raise ValueError("use first and last masked stroke pixels with context")
        along = direction*np.arange(1,6)
        idx = y+cross, x+along[:,None]
        if mask[idx].any():
            raise ValueError("reference overlaps mask")
        band = gray[idx].astype(float)
        centers, _, _ = line_stats(band)
        slope, shift = np.polyfit(along, centers, 1)
        if max(abs(centers-slope*along-shift)) > .5:
            raise ValueError("reference is not locally straight")
        ink = np.median(band[0,[0,1,-2,-1]]) - band[0]
        return y+shift, slope, centers[0], np.maximum(ink,0)

    a, da, ca, pa = sample(x0, y0, -1)
    b, db, cb, pb = sample(x1, y1, 1)
    out = gray.copy()
    for x in range(x0, x1+1):
        t = (x-x0)/(x1-x0)
        center = a+(b-a)*t*t*(3-2*t)+(x1-x0)*t*(1-t)*((1-t)*da-t*db)
        y = round(center)+cross
        if y.min()<0 or y.max()>=gray.shape[0] or not mask[round(center), x]:
            raise ValueError("fitted line leaves the gap")
        y = y[mask[y,x]]
        ink = ((1-t)*np.interp(y-center+ca, cross, pa, left=0, right=0) +
               t*np.interp(y-center+cb, cross, pb, left=0, right=0))
        out[y,x] = np.maximum(0, np.rint(gray[y,x]-ink))
    return out
