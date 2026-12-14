"""Preflight one native hard-mask patch. Never resample or contact Photoshop."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from check_seams import read, scan
import screen


def prepare(before_path, source, prefix, origin, ppi=None, mask_path=None, fills=(), screens=()):
    before = read(before_path)
    with Image.open(before_path) as im:
        dpi = im.info.get("dpi")
    if ppi is None:
        if not dpi or abs(dpi[0]-dpi[1]) > .05:
            raise ValueError("supply PSD --ppi")
        ppi = dpi[0]
    if not np.isfinite(ppi) or ppi <= 0 or dpi and max(abs(d-ppi) for d in dpi) > .05:
        raise ValueError("check PSD resolution against original preview")
    with Image.open(source) as im:
        if im.format != "PNG" or im.mode not in ("RGBA", "LA", "RGB", "L"):
            raise ValueError("need 8-bit PNG")
        rgb = np.array(im.convert("RGB"))
        if mask_path:
            if "A" in im.getbands():
                raise ValueError("use opaque RGB or L with separate mask")
            with Image.open(mask_path) as matte:
                if matte.mode != "L" or matte.format != "PNG":
                    raise ValueError("expected grayscale mask PNG")
                alpha = np.asarray(matte)
        else:
            if "A" not in im.getbands():
                raise ValueError("supply a transparent patch or an explicit --mask")
            alpha = np.asarray(im.getchannel("A"))
    if before.shape != rgb.shape or alpha.shape != rgb.shape[:2]:
        raise ValueError("native crop size mismatch")
    if np.any((alpha != 0) & (alpha != 255)):
        raise ValueError("soft edge: use selection mask, not place")
    mask = alpha > 0
    for box in fills:
        s = screen.region(box, origin, mask.shape)
        ref = before[s]
        if np.ptp(ref[~mask[s]], axis=-1).max(initial=0) > 2:
            raise ValueError("screen fill requires monochrome original")
        expected, *_ = screen.predict(ref[:,:,0], mask[s])
        rgb[s][mask[s]] = np.rint(expected[mask[s], None])
    after = np.where(mask[:,:,None], rgb, before)
    review = str(prefix)+"-review.png"
    _, _, issues = scan(before, after, mask, origin, review, [*screens, *fills])
    patch = Image.fromarray(np.dstack((rgb, alpha)))
    box = np.array(patch.getchannel("A").getbbox()) + np.tile(origin, 2)
    for suffix, im in [("-after", Image.fromarray(after.astype("uint8"))), ("-patch", patch)]:
        with Path(str(prefix)+suffix+".png").open("xb") as f:
            im.save(f, "PNG", dpi=(ppi, ppi))
    print(f"box={box.tolist()} ppi={ppi:.3f} review={review}")
    print("REVIEW REQUIRED" if issues else "SCAN CLEAR - visual check required")
    return int(bool(issues))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("source")
    p.add_argument("prefix")
    p.add_argument("--origin", nargs=2, type=int, required=True)
    p.add_argument("--ppi", type=float)
    p.add_argument("--mask")
    for option in ("--screen", "--fill-screen"):
        p.add_argument(option, nargs=4, type=int, default=[], action="append", metavar=("L","T","R","B"))
    args = p.parse_args()
    try:
        raise SystemExit(prepare(args.before, args.source, args.prefix, args.origin,
                                 args.ppi, args.mask, args.fill_screen, args.screen))
    except (OSError, ValueError) as exc:
        p.error(str(exc))
