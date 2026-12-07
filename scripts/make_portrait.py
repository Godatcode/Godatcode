#!/usr/bin/env python3
"""
Turn a portrait photo into ASCII rows for the hero card (data/portrait.json).

Run once, locally, whenever the photo changes (the daily workflow only reads the JSON):

    pip install rembg onnxruntime opencv-python-headless pillow numpy
    python scripts/make_portrait.py source-photo.png

Steps: cut the subject out of the background, smooth skin and fabric texture while keeping
edges, stretch tones so skin lands light and hair/glasses stay dark, darken thin line work
(eyes, glasses, mouth) so it survives the low resolution, crop a square around head and
shoulders, then map luminance onto a density ramp.
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image
from rembg import remove

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "source-photo.png")
OUT = os.path.join(ROOT, "data", "portrait.json")

COLS = int(os.environ.get("COLS", 180))
ROWS = round(COLS * 8 / 15)            # monospace cells are ~8:15
RAMP = " .`:-=+*cs#%@"                 # light -> dense
GAMMA = float(os.environ.get("GAMMA", 0.7))
BLANK = float(os.environ.get("BLANK", 0.85))   # lighter than this prints as a space
LINES = float(os.environ.get("LINES", 1.0))   # how hard thin dark strokes are pushed
ZOOM = float(os.environ.get("ZOOM", 2.6))     # crop side as a multiple of the face width
SKIN = float(os.environ.get("SKIN", 75))      # face percentile that maps to white
HEADROOM = float(os.environ.get("HEADROOM", 0.05))  # space above the hair, as a share of the crop
SHIFT = float(os.environ.get("SHIFT", -0.15))  # nudge the crop sideways, in face widths
CLAHE = float(os.environ.get("CLAHE", 0))  # local contrast for uneven light (0 = off)


def find_head(alpha):
    """Head box from the cut-out's silhouette: in a head-and-shoulders shot the subject is
    narrow from the crown down to the neck, then widens sharply at the shoulders."""
    solid = alpha > 128
    widths = solid.sum(axis=1)
    rows = np.nonzero(widths)[0]
    crown = rows[0]
    head_w = np.percentile(widths[crown:crown + max(len(rows) // 4, 1)], 90)
    below = np.nonzero(widths[crown:] > head_w * 1.6)[0]
    shoulders = crown + (below[0] if len(below) else len(rows) // 2)
    shoulders = min(shoulders, crown + int(head_w * 1.4))   # sloping shoulders: cap at a head's height
    cols = np.nonzero(solid[crown:shoulders].any(axis=0))[0]
    xs = np.nonzero(solid[crown + (shoulders - crown) // 2])[0]   # mid-face row
    x0, x1 = (xs[0], xs[-1]) if len(xs) else (cols[0], cols[-1])
    return int(x0), int(crown), int(x1 - x0), int(shoulders - crown)


def prepare(path):
    cut = remove(Image.open(path).convert("RGBA"))
    rgb = np.array(cut.convert("RGB"))
    alpha = np.array(cut.split()[-1])
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    smooth = gray
    for _ in range(3):
        smooth = cv2.bilateralFilter(smooth, 9, 40, 9)
    if CLAHE:  # even out side lighting so the shadowed half of the face keeps detail
        smooth = cv2.createCLAHE(clipLimit=CLAHE, tileGridSize=(8, 8)).apply(smooth)
    fx, fy, fw, fh = find_head(alpha)

    face = smooth[fy:fy + fh, fx:fx + fw]
    lo, hi = np.percentile(face, [3, SKIN])
    tone = np.clip((smooth.astype(np.float32) - lo) / max(hi - lo, 1), 0, 1)
    fine = cv2.GaussianBlur(smooth, (0, 0), 1.0).astype(np.float32)
    coarse = cv2.GaussianBlur(smooth, (0, 0), 4).astype(np.float32)
    ridges = np.clip((coarse - fine) / 22.0, 0, 1)
    img = np.clip(tone - LINES * ridges, 0, 1) * 255

    mask = cv2.GaussianBlur(alpha.astype(np.float32) / 255.0, (0, 0), 1.0)
    img = img * mask + 255.0 * (1 - mask)
    # Trace the silhouette so a white shirt still reads as shoulders.
    edge = cv2.morphologyEx((alpha > 128).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    img[edge > 0] = np.minimum(img[edge > 0], 90)

    # Square crop centred on the face: head, neck and the top of the shoulders.
    side = int(fw * ZOOM)
    cx = fx + fw // 2 + int(fw * SHIFT)
    x0, top = cx - side // 2, int(fy - side * HEADROOM)
    canvas = np.full((side, side), 255, np.uint8)
    sx0, sy0 = max(x0, 0), max(top, 0)
    sx1, sy1 = min(x0 + side, img.shape[1]), min(top + side, img.shape[0])
    canvas[sy0 - top:sy1 - top, sx0 - x0:sx1 - x0] = img[sy0:sy1, sx0:sx1].astype(np.uint8)
    if os.environ.get("DEBUG"):
        Image.fromarray(canvas, mode="L").save(os.environ["DEBUG"])
    return Image.fromarray(canvas, mode="L")


def to_ascii(im):
    px = im.resize((COLS, ROWS), Image.LANCZOS).load()
    rows = []
    for y in range(ROWS):
        row = []
        for x in range(COLS):
            lum = (px[x, y] / 255.0) ** GAMMA
            row.append(" " if lum >= BLANK else RAMP[min(len(RAMP) - 1, int((1 - lum) * (len(RAMP) - 1) + 0.5))])
        rows.append("".join(row).rstrip())
    while rows and not rows[-1].strip():
        rows.pop()
    return rows


if __name__ == "__main__":
    rows = to_ascii(prepare(SRC))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"cols": COLS, "rows": rows}, f, indent=0)
    print(f"wrote {OUT}: {COLS} x {len(rows)}")
