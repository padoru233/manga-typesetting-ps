"""Read Photoshop 8-bit PSD layer records without decoding image data."""
import argparse
import struct
from pathlib import Path


def records(f):
    def read(fmt):
        spec = struct.Struct(">" + fmt)
        return spec.unpack(f.read(spec.size))

    if read("4sH") != (b"8BPS", 1) or read("6xHIIH")[-1] != 8:
        raise ValueError("Expected 8-bit PSD v1")
    f.seek(2, 1)
    for _ in range(2):
        f.seek(read("I")[0], 1)
    section, size, count = read("IIh")
    if not section or not size:
        raise ValueError("Missing layer info")
    layers = []
    for _ in range(abs(count)):
        top, left, bottom, right, n = read("iiiiH")
        channels = [read("hI")[0] for _ in range(n)]
        flags, extra = read("10xBxI")
        end = f.tell() + extra
        length = read("I")[0]
        mask = f.read(length)
        f.seek(read("I")[0], 1)
        name = read("B")[0]
        f.seek(name + (-(name + 1) % 4), 1)
        layer_id = None
        divider = 0
        while f.tell() + 12 <= end:
            sig, key, length = read("4s4sI")
            if sig != b"8BIM" or f.tell() + length > end:
                raise ValueError("Invalid layer block")
            if key == b"lyid" and length == 4:
                layer_id = read("I")[0]
            elif key in (b"lsct", b"lsdk") and length >= 4:
                divider = read("I")[0]
                f.seek(length - 4, 1)
            else:
                f.seek(length, 1)
        f.seek(end)
        active = -2 in channels and len(mask) >= 18 and not mask[17] & 2
        layers.append((layer_id, (left, top, right, bottom), not flags & 2, active, divider))
    # File order is bottom-up. A group header follows its children.
    visible = [True]
    for i in reversed(range(len(layers))):
        key, box, own, mask, divider = layers[i]
        shown = own and visible[-1]
        layers[i] = key, box, shown, mask
        if divider in (1, 2):
            visible.append(shown)
        elif divider == 3:
            visible.pop()
    if len(visible) != 1:
        raise ValueError("Invalid group structure")
    return layers


def verify(rows, base, repair, text, box):
    def index(target):
        hits = [i for i, row in enumerate(rows) if row[0] == target]
        if len(hits) != 1:
            raise ValueError(f"Missing or ambiguous layer {target}")
        return hits[0]

    b, r = index(base), index(repair)
    if b >= r or (text is not None and r >= index(text)):
        raise ValueError("Invalid layer order")
    if not rows[b][2] or not rows[r][2] or not rows[r][3]:
        raise ValueError("Hidden base/repair or missing/disabled pixel mask")
    if tuple(box) != rows[r][1]:
        raise ValueError(f"Unexpected bounds {rows[r][1]}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("psd", type=Path)
    p.add_argument("base", type=int)
    p.add_argument("repair", type=int)
    p.add_argument("box", nargs=4, type=int)
    p.add_argument("--text", type=int)
    args = p.parse_args()
    with args.psd.open("rb") as f:
        layers = records(f)
    verify(layers, args.base, args.repair, args.text, args.box)
    print("OK", args.repair, args.box)
