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
}

# ramp palettes map a weighted sum of the bands through color stops
# instead of mixing bands into RGB channels; for single-hue looks that
# must sit on a themed base color. The stop at 0 is the background, so
# ramps never produce pure black.
RAMPS = {
    'cobalt': {
        'weights': (0.25, 0.35, 0.40),
        'stops': [(0.00, '0e1216'),
                  (0.45, '1e3a8a'),
                  (0.78, '3b82f6'),
                  (1.00, 'bcd3ff')],
    },

    'magma': {
        'weights': (0.25, 0.35, 0.40),
        'stops': [(0.00, '0e1216'),
                  (0.45, '7f1d1d'),
                  (0.78, 'f97316'),
                  (1.00, 'fed7aa')],
    },
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--hist', required=True, help='input .npy path')
    ap.add_argument('--out', required=True, help='output .png path')
    ap.add_argument('--palette', default='classic',
                    choices=sorted(PALETTES) + sorted(RAMPS))
    ap.add_argument('--gamma', type=float, default=2.2,
                    help='per-band lift before mixing')
    ap.add_argument('--percentile', type=float, default=99.8,
                    help='nonzero-count percentile mapped to full brightness')
    ap.add_argument('--black', type=float, default=0.03,
                    help='black point: values below this crush to 0')
    ap.add_argument('--resize', default=None,
                    help='ImageMagick geometry, e.g. 2560x1440')
    ap.add_argument('--weights', default=None,
                    help='ramp palettes only: shallow,mid,deep band '
                         'weights overriding the palette defaults')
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

    if a.palette in RAMPS:
        spec = RAMPS[a.palette]
        w = (np.asarray([float(x) for x in a.weights.split(',')])
             if a.weights else np.asarray(spec['weights']))
        v = np.einsum('b,byx->yx', w, bands)

        # the weighted sum rarely reaches 1.0 on its own, which would
        # leave the top stops unused; renormalize so the hottest pixels
        # span the full ramp.
        v /= max(np.percentile(v, 99.95), 1e-9)

        v = np.clip((v - a.black) / (1.0 - a.black), 0.0, 1.0)

        xs = [pos for pos, _ in spec['stops']]
        cols = np.array([[int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
                         for _, c in spec['stops']])
        rgb = np.stack([np.interp(v, xs, cols[:, ch]) for ch in range(3)])
    else:
        mix = np.asarray(PALETTES[a.palette])
        rgb = np.einsum('cb,byx->cyx', mix, bands)
        rgb = np.clip((rgb - a.black) / (1.0 - a.black), 0.0, 1.0)
    img = (rgb * 255.0 + 0.5).astype(np.uint8).transpose(1, 2, 0)

    H, W = img.shape[:2]
    ppm = b'P6\n%d %d\n255\n' % (W, H) + img.tobytes()

    cmd = ['magick', 'ppm:-']
    if a.resize:
        cmd += ['-resize', a.resize]
    cmd += ['-strip', '-define', 'png:compression-level=9', a.out]
    subprocess.run(cmd, input=ppm, check=True)
    print(a.out)


if __name__ == '__main__':
    main()
