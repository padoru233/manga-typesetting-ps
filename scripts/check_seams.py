"""Read-only checks on native, registered manga crops (Pillow + NumPy)."""
import argparse
import numpy as np
from PIL import Image


def read(path, mask=False):
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode not in ("L", "RGB", "RGBA", "LA"):
            raise ValueError(f"Expected 8-bit PNG: {path}")
        if mask:
            if "A" in im.getbands():
                return np.asarray(im.getchannel("A")) > 0
            if im.mode != "L":
                raise ValueError("Use a transparent patch or grayscale mask")
            return np.asarray(im) > 0
        if "A" in im.getbands() and im.getchannel("A").getextrema()[0] != 255:
            raise ValueError("Flatten the preview on its real background")
        return np.asarray(im.convert("RGB"), dtype=float)


def jumps(gray, mask, before, screened):
    """Find sustained steps between flat strips at mask edges, including diagonals."""
    for axis in (0, 1):
        a, m = (gray, mask) if axis == 0 else (gray.T, mask.T)
        original = before if axis == 0 else before.T
        verified = screened if axis == 0 else screened.T
        y, x = np.where(m[:, 1:] != m[:, :-1])
        keep = (x >= 2) & (x + 3 < a.shape[1])
        y, x = y[keep], x[keep]
        cols = x[:, None] + np.arange(-2, 4)
        band = a[y[:, None], cols]
        sides = m[y[:, None], cols]
        flat = (np.ptp(band[:, :3], axis=1) <= 10) & (np.ptp(band[:, 3:], axis=1) <= 10)
        delta = band[:, 3] - band[:, 2]
        ok = flat & (np.abs(delta) >= 12) & (np.diff(sides, axis=1).sum(axis=1) == 1)
        # A sloping edge can move one pixel sideways between adjacent rows.
        runs = {}
        for row, col in zip(y[ok], x[ok]+1):
            step = a[row, col] - a[row, col-1]
            sign = np.sign(step)
            # An intact edge or a verified dot pattern must not hide a new step further along.
            checked = verified[row, col] and verified[row, col-1]
            status = "SCREEN" if checked else (
                "UNCHANGED" if step == original[row, col]-original[row, col-1] else "STEP")
            prev = max((runs.get((row-1, col+d, sign, status), ())
                        for d in (-1, 0, 1)), key=len)
            run = prev + ((row, col),)
            runs[row, col, sign, status] = run[-4:]
            if len(run) == 4:
                rows, cols = np.array(run).T
                old = original[rows, cols] - original[rows, cols-1]
                new = a[rows, cols] - a[rows, cols-1]
                sy, sx = run[0]
                u, v = (sx, sy) if axis == 0 else (sy, sx)
                yield u, v, "x" if axis == 0 else "y", old, new, status


def scan(before, after, mask, origin, review=None, screens=()):
    if before.shape != after.shape or before.shape[:2] != mask.shape or min(origin) < 0:
        raise ValueError("check native dimensions and crop origin")
    changed = np.any(before != after, axis=2)
    if not (changed & mask).any() or mask.all():
        raise ValueError("need both changed pixels and original context")
    if mask[[0, -1]].any() or mask[:, [0, -1]].any():
        raise ValueError("mask touches crop edge: include context around every repair")
    outside = np.count_nonzero(changed & ~mask)
    print(f"outside_changes={outside}")
    weights = [0.299, 0.587, 0.114]
    gray = after @ weights
    issues = []
    x, y = origin
    original = before @ weights
    screened = np.zeros_like(mask)
    for box in screens:
        import screen
        s = screen.region(box, origin, mask.shape)
        print("screen_box", *box)
        try:
            if screen.check(original[s], gray[s], mask[s]):
                screened[s] = True
                continue
        except ValueError as exc:
            print("SCREEN INCOMPLETE", exc)
        yy, xx = np.where(mask[s])
        if not len(xx):
            raise ValueError("no mask in screen box")
        center = np.argmin((xx-xx.mean())**2 + (yy-yy.mean())**2)
        issues.append((s[1].start+xx[center], s[0].start+yy[center]))
    for u, v, axis, old, new, label in jumps(gray, mask, original, screened):
        print(f"{label} {x+u},{y+v} axis={axis} median_delta="
              f"{np.median(old):+.1f}->{np.median(new):+.1f}")
        if label == "STEP":
            issues.append((u, v))
    if review:
        from review import sheet
        sheet(before, after, mask, origin, issues, review)
    return gray, outside, issues


def line_stats(band):
    # One isolated dark stroke on a locally uniform light background.
    bg = np.median(band[:, [0, 1, -2, -1]], axis=1)
    ink = np.maximum(0, bg[:, None] - band)
    peak = ink.max(axis=1)
    half = ink >= peak[:, None] / 2
    if (peak.min() < 15 or half[:, [0, -1]].any() or
            (np.diff(half, axis=1).sum(axis=1) != 2).any()):
        raise ValueError("missing, clipped, faint or multiple strokes")
    ink[ink < peak[:, None] * 0.12] = 0
    mass = ink.sum(axis=1)
    center = ink @ (np.arange(band.shape[1]) - band.shape[1]//2) / mass
    return center, mass / peak, band.min(axis=1)


def probe(gray, mask, origin, kind, args):
    x, y, direction, radius = args
    x, y, r = int(x), int(y), int(radius)
    if direction not in ("R", "L", "U", "D") or r < 2:
        raise ValueError("expected R/L/U/D and radius >= 2")
    horizontal = direction in ("R", "L")
    along = np.arange(-5, 0 if mask is None else 5)[:, None] * (1 if direction in ("R", "D") else -1)
    cross = np.arange(-r, r+1)
    dx, dy = (along, cross) if horizontal else (cross, along)
    xx, yy = x-origin[0]+dx, y-origin[1]+dy
    if xx.min() < 0 or yy.min() < 0 or xx.max() >= gray.shape[1] or yy.max() >= gray.shape[0]:
        raise ValueError("probe outside crop")
    band = gray[yy, xx]
    normal = y if horizontal else x
    if mask is None:
        if kind == "tone":
            print(f"gray={band.mean():.1f} std={band.std():.1f}")
        else:
            c, w, g = line_stats(band)
            slope, offset = np.polyfit(np.arange(-5, 0), c, 1)
            if np.max(abs(c - (np.arange(-5, 0)*slope+offset))) > 0.5:
                raise ValueError("reference is not locally straight")
            print(f"target={normal+offset:.2f} slope={slope:.3f} width={np.median(w):.2f} "
                  f"gray={np.median(g):.0f} profile={np.round(band[-1]).astype(int).tolist()}")
        return True
    inside = mask[yy, xx]
    if inside[4, r] or not inside[5, r]:
        raise ValueError("start at first masked pixel, pointing into patch")
    if kind == "tone":
        if inside[:5].any() or not inside[5:].all():
            raise ValueError("tone windows straddle mask")
        a, b = band[:5], band[5:]
        diff, spread = abs(a.mean()-b.mean()), abs(a.std()-b.std())
        print(f"gray={a.mean():.1f}->{b.mean():.1f} std={a.std():.1f}->{b.std():.1f}")
        return diff <= 5 and spread <= max(2, 0.3*a.std())
    # Always report the actual junction, even if a nearby crossing prevents fitting.
    pair, _, values = line_stats(band[4:6])
    print(f"adjacent={normal+pair[0]:.2f}->{normal+pair[1]:.2f} "
          f"delta={pair[1]-pair[0]:+.2f}px gray={values[0]:.0f}->{values[1]:.0f}", end=" ")
    if inside[:5].any() or not inside[5:, r].all():
        raise ValueError("need five clean references and five repaired centers")
    center, width, dark = line_stats(band)
    slope, offset = np.polyfit(np.arange(-5, 0), center[:5], 1)
    predicted = slope * np.arange(-5, 5) + offset
    if np.max(abs(predicted[:5]-center[:5])) > 0.5:
        raise ValueError("reference is not locally straight")
    shift = np.max(abs(center[5:]-predicted[5:]))
    turn = abs(np.polyfit(np.arange(5), center[5:], 1)[0]-slope)
    # Average across sections: a clean slope can alternate between pixel centers.
    w, w2 = width[:5].mean(), width[5:].mean()
    g, g2 = dark[:5].mean(), dark[5:].mean()
    print(f"max_shift={shift:.2f}px slope_delta={turn:.3f} "
          f"width={w:.2f}->{w2:.2f} mean_dark={g:.1f}->{g2:.1f}")
    return (shift <= 0.5 and turn <= 0.15 and abs(w2-w) <= max(0.5, 0.15*w)
            and abs(g2-g) <= 8)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after", nargs="?")
    p.add_argument("mask", nargs="?")
    p.add_argument("--origin", nargs=2, type=int)
    p.add_argument("--screen", nargs=4, type=int, default=[], action="append", metavar=("L","T","R","B"))
    p.add_argument("--review", help="write a comparison PNG")
    for kind in ("line", "tone"):
        p.add_argument("--"+kind, nargs=4, action="append", default=[], metavar=("X", "Y", "DIR", "RADIUS"))
    args = p.parse_args()
    has_origin = args.origin is not None
    args.origin = args.origin or (0, 0)
    before = read(args.before)
    if args.after is None:
        if args.screen or args.review:
            p.error("screen check and review need before, after and mask")
        if not (args.line or args.tone):
            p.error("supply reference probes or after and mask")
        print("REFERENCE ONLY")
        return check_probes(before @ [0.299, 0.587, 0.114], None, args)
    if not args.mask:
        p.error("missing mask")
    after = read(args.after)
    mask = read(args.mask, True)
    x, y = args.origin
    h, w = before.shape[:2]
    if mask.shape != (h, w):
        if not has_origin:
            p.error("full-page mask requires --origin X Y for the crop")
        mask = mask[y:y+h, x:x+w]
    try:
        gray, outside, issues = scan(before, after, mask, args.origin, args.review, args.screen)
    except ValueError as exc:
        p.error(str(exc))
    probes = check_probes(gray, mask, args)
    ok = not outside and not issues and probes == 0
    print("SCAN CLEAR - visual check required" if ok else "REVIEW REQUIRED")
    return 2 if outside else (0 if ok else 1)


def check_probes(gray, mask, args):
    ok = True
    for kind in ("line", "tone"):
        for spec in getattr(args, kind):
            print(kind, *spec, end=" ")
            try:
                passed = probe(gray, mask, args.origin, kind, spec)
            except ValueError as exc:
                print("INCOMPLETE", exc)
                passed = False
            if not passed:
                print("REVIEW", kind, *spec)
                ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
