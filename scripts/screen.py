"""Estimate a periodic monochrome screen from clean pixels around a masked gap."""
import numpy as np


def lattice(signal, clean):
    # Normalized autocorrelation, excluding both holes and wrapped samples.
    h, w = signal.shape
    shape = (2*h, 2*w)
    def fft(a):
        return np.fft.rfft2(a, s=shape, axes=(0, 1))
    def corr(a, b):
        return np.fft.irfft2(a * b.conj(), s=shape, axes=(0, 1))
    f = fft(signal * clean)
    m = fft(clean)
    energy = corr(fft(signal**2 * clean), m)
    reverse = energy[(-np.arange(2*h)) % (2*h)][:, (-np.arange(2*w)) % (2*w)]
    ac = corr(f, f) / np.sqrt(np.maximum(energy * reverse, 1))
    ac[corr(m, m) < clean.sum() * .35] = 0
    peak = ac >= .90
    # A stripe has a ridge, not an isolated two-dimensional maximum.
    for offset in ((1,0), (0,1), (1,1), (1,-1)):
        for sign in (-1, 1):
            peak &= ac > np.roll(ac, np.multiply(offset, sign), (0, 1)) + .001
    vectors = []
    for y, x in zip(*np.where(peak)):
        x = int(x if x < w else x-2*w)
        y = int(y if y < h else y-2*h)
        if (y > 0 or y == 0 and x > 0) and 3*abs(x) <= w and 3*y <= h:
            vectors.append((x, y))
    vectors.sort(key=lambda v: v[0]**2 + v[1]**2)
    if vectors:
        a, b = vectors[0]
        for c, d in vectors[1:]:
            if abs(a*d-b*c) >= 2 and abs(a*d-b*c) >= .5*np.hypot(a,b)*np.hypot(c,d):
                return (a, b), (c, d)
    raise ValueError("need two reliable screen periods; check sample, scale or line art")


def predict(gray, mask):
    """Fit tone by lattice phase and position along the local density gradient."""
    clean = ~mask
    if not mask.any() or clean.sum() < 128:
        raise ValueError("need a gap and clean surrounding screen")
    y, x = np.indices(gray.shape)
    plane = np.column_stack((x[clean], y[clean], np.ones(clean.sum())))
    dx, dy, base = np.linalg.lstsq(plane, gray[clean], rcond=None)[0]
    signal = gray - (base + dx*x + dy*y)
    contrast = signal[clean].std()
    if contrast < 5:
        raise ValueError("insufficient screen contrast")
    (a,b), (c,d) = lattice(signal, clean)
    area = abs(a*d-b*c)
    # Adjacent slanted rows have the same phase only modulo both basis vectors.
    phase = ((d*x-c*y) % area)*area + ((a*y-b*x) % area)
    strength = np.hypot(dx, dy)
    pos = (dx*x+dy*y) / max(strength, 1e-9)
    gradient = np.ptp(pos[clean])*strength > 8
    period = max(np.hypot(a,b), np.hypot(c,d))
    bins = np.rint(pos / period).astype(int) if gradient else np.zeros_like(x)
    expected = np.empty(gray.shape, dtype=float)
    # Fit each phase separately so dot edges can move as ink coverage changes.
    order = np.argsort(phase.ravel())
    keys = phase.ravel()[order]
    for idx in np.split(order, np.flatnonzero(np.diff(keys))+1):
        donors = idx[clean.ravel()[idx]]
        if donors.size < 6:
            raise ValueError("not enough clean repeats of every dot phase")
        levels, group = np.unique(bins.ravel()[donors], return_inverse=True)
        values = np.bincount(group, weights=gray.ravel()[donors])/np.bincount(group)
        where = pos.ravel()[idx] / period
        if gradient and (where.min() < levels[0]-1.5 or where.max() > levels[-1]+1.5):
            raise ValueError("need samples on both sides of gradient")
        expected.ravel()[idx] = np.interp(where, levels, values)
    residual = np.abs(gray[clean]-expected[clean])
    if np.percentile(residual, 99) > max(10, contrast):
        raise ValueError("check for line art or outliers in screen sample")
    noise = np.sqrt(np.mean(residual**2))
    if noise > .3*contrast:
        raise ValueError("unstable screen phase or mixed materials")
    print(f"periods=({a},{b}) ({c},{d}) gradient={gradient} reference_rms={noise:.2f}")
    return expected, contrast, noise, int(np.ceil(period))


def region(box, origin, shape):
    l, t, r, b = np.array(box)-np.tile(origin, 2)
    if not (0 <= l < r <= shape[1] and 0 <= t < b <= shape[0]):
        raise ValueError("screen box outside crop")
    return np.s_[t:b, l:r]


def check(before, after, mask):
    expected, contrast, noise, period = predict(before, mask)
    diff = after-expected
    # Compare small windows too: opposite phase errors can cancel in the mean.
    step = 2*period
    worst = 0
    for y in range(0, mask.shape[0], step):
        for x in range(0, mask.shape[1], step):
            s = np.s_[y:y+step, x:x+step]
            errors = diff[s][mask[s]]
            if errors.size:
                worst = max(worst, np.sqrt(np.mean(errors**2)))
    ink = -diff[mask].mean()
    ok = worst <= max(5, min(.4*contrast, 3*noise+3)) and abs(ink) <= max(4, noise)
    print(f"SCREEN ink_delta={ink:+.2f} worst_rms={worst:.2f}", "OK" if ok else "REVIEW")
    return ok
