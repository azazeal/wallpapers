#!/usr/bin/env python3
"""Turns a nebulabrot histogram (.npy from nebulabrot.py) into a PNG.

Each band is normalized against a high percentile of its nonzero counts and
gamma-lifted, then the three bands are mixed into RGB through a named
palette. ImageMagick does the PNG encode (and optional resize).
"""

import argparse
import subprocess

import numpy as np

# rows are R, G, B; columns are (shallow, mid, deep) band weights
PALETTES = {
    'classic': [[0.05, 0.30, 1.00],
                [0.05, 0.90, 0.40],
                [0.95, 0.35, 0.10]],

    'ember':   [[0.25, 0.80, 1.00],
                [0.05, 0.30, 0.55],
                [0.08, 0.05, 0.12]],

    'violet':  [[0.30, 0.35, 0.85],
                [0.05, 0.15, 0.45],
                [0.75, 0.55, 0.90]],

    'abyss':   [[0.02, 0.10, 0.55],
                [0.25, 0.55, 0.85],
                [0.55, 0.85, 0.95]],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--hist', required=True, help='input .npy path')
    ap.add_argument('--out', required=True, help='output .png path')
    ap.add_argument('--palette', default='classic', choices=sorted(PALETTES))
    ap.add_argument('--gamma', type=float, default=2.2,
                    help='per-band lift before mixing')
    ap.add_argument('--percentile', type=float, default=99.8,
                    help='nonzero-count percentile mapped to full brightness')
    ap.add_argument('--black', type=float, default=0.03,
                    help='black point: values below this crush to 0')
    ap.add_argument('--resize', default=None,
                    help='ImageMagick geometry, e.g. 2560x1440')
    a = ap.parse_args()

    hist = np.load(a.hist).astype(np.float64)

    chans = []
    for b in range(3):
        h = hist[b]
        nz = h[h > 0]
        scale = np.percentile(nz, a.percentile) if nz.size else 1.0
        v = np.clip(h / max(scale, 1.0), 0.0, 1.0)
        chans.append(v ** (1.0 / a.gamma))
    bands = np.stack(chans)  # (shallow, mid, deep), each (H, W) in [0, 1]

    mix = np.asarray(PALETTES[a.palette])
    rgb = np.einsum('cb,byx->cyx', mix, bands)

    rgb = np.clip((rgb - a.black) / (1.0 - a.black), 0.0, 1.0)
    img = (rgb * 255.0 + 0.5).astype(np.uint8).transpose(1, 2, 0)

    H, W = img.shape[:2]
    ppm = b'P6\n%d %d\n255\n' % (W, H) + img.tobytes()

    cmd = ['magick', 'ppm:-']
    if a.resize:
        cmd += ['-resize', a.resize]
    cmd += [a.out]
    subprocess.run(cmd, input=ppm, check=True)
    print(a.out)


if __name__ == '__main__':
    main()
