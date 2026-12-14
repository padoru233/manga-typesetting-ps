"""Local comparison and 3x detail crops. Coordinates refer to the source PSD."""
from PIL import Image, ImageDraw


def sheet(before, after, mask, origin, issues, path):
    images = [Image.fromarray(a.astype("uint8")) for a in (before, after, mask*255)]
    l, t, r, b = images[-1].getbbox()
    w, h = images[0].size
    rect = max(0,l-12), max(0,t-12), min(w,r+12), min(h,b+12)
    col = max(150, rect[2]-rect[0])
    top = rect[3]-rect[1]+24
    points = issues[:12]
    page = Image.new("RGB", (3*col, top+len(points)*170), "#242424")
    draw = ImageDraw.Draw(page)
    for i, (name, im) in enumerate(zip(("Before", "After", "Mask"), images)):
        draw.text((i*col+4, 4), name, fill="white")
        page.paste(im.crop(rect), (i*col, 22))
        for j, (x, y) in enumerate(points):
            row = top+170*j
            if i == 0:
                draw.text((4, row), f"({origin[0]+x}, {origin[1]+y})  3x", fill="white")
            box = max(x-24,0), max(y-24,0), min(x+24,w), min(y+24,h)
            detail = im.crop(box)
            page.paste(detail.resize((detail.width*3, detail.height*3), Image.Resampling.NEAREST),
                       (i*col, row+20))
    with open(path, "xb") as f:
        page.save(f, "PNG")
    if len(issues) > len(points):
        print(f"Review sheet shows first {len(points)} of {len(issues)} points")
