#!/usr/bin/env python3
"""Local image helpers for the Nano Banana 3 skill. They never call Gemini and spend no credits.

  imgtools.py info  <img>...                     format, size, alpha range, opaque bounding box
  imgtools.py preview <img> -o out.jpg            show transparency on a checkerboard (to review cutouts)
  imgtools.py trim  <img> -o out.png [--pad 16]   crop a transparent PNG to its visible pixels
  imgtools.py mark  <img> -o marked.png --box x,y,w,h [--box ...]
                                                  draw bold red boxes on a COPY (to point at an object)
  imgtools.py mask  <img> -o mask.png --box x,y,w,h [--box ...]
                                                  binary white-on-black PNG mask of the same size (API use)
  imgtools.py stack <layer0> <layer1> ... -o out.png
                                                  alpha-composite layers bottom to top (layer 0 first)
  imgtools.py grid  <img>... -o sheet.jpg [--cols 3]
                                                  contact sheet to compare variations side by side

Needs Pillow: pip install pillow
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:
    print("Pillow is missing: pip install pillow", file=sys.stderr)
    sys.exit(3)

ALPHA_EMPTY = 16  # alpha below this counts as empty (generated PNGs can carry alpha 1..5 noise)


def parse_box(text: str) -> tuple[int, int, int, int]:
    try:
        x, y, w, h = (int(float(v)) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("box must be x,y,w,h in pixels")
    return x, y, x + w, y + h


def visible_bbox(im: Image.Image):
    if "A" not in im.getbands():
        return (0, 0, *im.size)
    return im.getchannel("A").point(lambda a: 255 if a >= ALPHA_EMPTY else 0).getbbox()


def cmd_info(args):
    for p in args.images:
        with Image.open(p) as im:
            line = f"{p}  {im.format} {im.mode} {im.size[0]}x{im.size[1]}"
            if "A" in im.getbands():
                lo, hi = im.getchannel("A").getextrema()
                line += f"  alpha={lo}..{hi}  transparent={'yes' if lo < 255 else 'no'}"
                line += f"  visible_bbox={visible_bbox(im)}"
            else:
                line += "  alpha=none"
            print(line)


def checkerboard(size, cell=32):
    board = Image.new("RGB", size, (235, 235, 235))
    draw = ImageDraw.Draw(board)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if (x // cell + y // cell) % 2:
                draw.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(200, 200, 200))
    return board


def cmd_preview(args):
    with Image.open(args.image) as im:
        rgba = im.convert("RGBA")
    board = checkerboard(rgba.size).convert("RGBA")
    board.alpha_composite(rgba)
    board.convert("RGB").save(args.out, quality=90)
    print(f"SAVED {args.out}")


def cmd_trim(args):
    with Image.open(args.image) as im:
        rgba = im.convert("RGBA")
    box = visible_bbox(rgba)
    if not box:
        sys.exit("the image is fully transparent")
    x0, y0, x1, y1 = box
    pad = args.pad
    box = (max(0, x0 - pad), max(0, y0 - pad), min(rgba.width, x1 + pad), min(rgba.height, y1 + pad))
    rgba.crop(box).save(args.out)
    print(f"SAVED {args.out} {box[2] - box[0]}x{box[3] - box[1]}")


def cmd_mark(args):
    with Image.open(args.image) as im:
        out = im.convert("RGB")
    draw = ImageDraw.Draw(out)
    width = max(4, round(min(out.size) * 0.008))
    for box in args.box:
        draw.rectangle(box, outline=(255, 0, 0), width=width)
    out.save(args.out)
    print(f"SAVED {args.out}")


def cmd_mask(args):
    with Image.open(args.image) as im:
        from PIL import ImageOps
        size = ImageOps.exif_transpose(im).size  # masks must match the EXIF-corrected base size
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    for box in args.box:
        draw.rectangle(box, fill=255)
    mask.save(args.out, format="PNG")
    print(f"SAVED {args.out} {size[0]}x{size[1]}")


def cmd_stack(args):
    layers = [Image.open(p).convert("RGBA") for p in args.layers]
    base = layers[0].copy()
    for layer in layers[1:]:
        if layer.size != base.size:
            layer = layer.resize(base.size, Image.LANCZOS)
        base.alpha_composite(layer)
    base.save(args.out)
    print(f"SAVED {args.out}")


def cmd_grid(args):
    thumbs = []
    for p in args.images:
        with Image.open(p) as im:
            rgba = im.convert("RGBA")
        rgba.thumbnail((args.size, args.size))
        tile = checkerboard(rgba.size, 16).convert("RGBA")
        tile.alpha_composite(rgba)
        thumbs.append(tile.convert("RGB"))
    cols = max(1, min(args.cols, len(thumbs)))
    rows = (len(thumbs) + cols - 1) // cols
    gap = 12
    cell_w = max(t.width for t in thumbs)
    cell_h = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (cols * cell_w + (cols + 1) * gap, rows * cell_h + (rows + 1) * gap), "white")
    for i, t in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(t, (gap + c * (cell_w + gap), gap + r * (cell_h + gap)))
    sheet.save(args.out, quality=88)
    print(f"SAVED {args.out}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("info"); s.add_argument("images", nargs="+"); s.set_defaults(fn=cmd_info)
    s = sub.add_parser("preview"); s.add_argument("image"); s.add_argument("-o", "--out", required=True)
    s.set_defaults(fn=cmd_preview)
    s = sub.add_parser("trim"); s.add_argument("image"); s.add_argument("-o", "--out", required=True)
    s.add_argument("--pad", type=int, default=0); s.set_defaults(fn=cmd_trim)
    for name, fn in (("mark", cmd_mark), ("mask", cmd_mask)):
        s = sub.add_parser(name); s.add_argument("image"); s.add_argument("-o", "--out", required=True)
        s.add_argument("--box", type=parse_box, action="append", required=True, help="x,y,w,h")
        s.set_defaults(fn=fn)
    s = sub.add_parser("stack"); s.add_argument("layers", nargs="+"); s.add_argument("-o", "--out", required=True)
    s.set_defaults(fn=cmd_stack)
    s = sub.add_parser("grid"); s.add_argument("images", nargs="+"); s.add_argument("-o", "--out", required=True)
    s.add_argument("--cols", type=int, default=3); s.add_argument("--size", type=int, default=480)
    s.set_defaults(fn=cmd_grid)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
