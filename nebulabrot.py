#!/usr/bin/env python3
"""Nebulabrot renderer.

Samples random points c on the complex plane, iterates z = z^2 + c, and for
every point that escapes, replays its orbit and adds each visited position
into one of three histograms picked by escape time (shallow, mid, deep).
The result is saved as a (3, H, W) uint32 .npy file; tone.py turns it into
an image.
"""

import argparse
import multiprocessing as mp
import time

import numpy as np


def parse_bands(spec):
    bands = []
    for part in spec.split(','):
        lo, hi = part.split(':')
        bands.append((int(lo), int(hi)))
    return bands


def escape_iters(c, max_iter):
    """First escape step for each point of c; 0 when it never escapes."""
    n = np.zeros(c.size, np.int32)
    idx = np.arange(c.size)
    z = np.zeros(c.size, np.complex128)
    cc = c

    with np.errstate(over='ignore', invalid='ignore'):
        for it in range(1, max_iter + 1):
            z = z * z + cc

            # escaped points stay in the active set until the next compaction
            # and keep iterating into inf/nan; the n == 0 guard keeps their
            # recorded escape step at first escape.
            esc = (z.real * z.real + z.imag * z.imag) > 4.0
            esc &= n[idx] == 0
            if esc.any():
                n[idx[esc]] = it

            if it % 32 == 0:
                keep = n[idx] == 0
                idx = idx[keep]
                z = z[keep]
                cc = cc[keep]
                if idx.size == 0:
                    break

    return n


def flush(hist, buf):
    if not buf:
        return

    counts = np.bincount(np.concatenate(buf), minlength=hist.size)
    flat = hist.ravel()
    np.add(flat, counts.astype(np.uint32), out=flat, casting='unsafe')


def splat(hist, c, n, band, view):
    """Replay escaped orbits, adding each visited point (and its mirror
    across the real axis) to that orbit's band histogram."""
    x0, y0, sx, sy, W, H, rot = view

    z = np.zeros(c.size, np.complex128)
    left = n.astype(np.int64)
    buf = []
    buf_n = 0
    step = 0

    with np.errstate(over='ignore', invalid='ignore'):
        while c.size:
            z = z * z + c
            act = left > 0

            for im in (z.imag, -z.imag):
                xv = im if rot else z.real
                yv = z.real if rot else im

                # finished orbits may hold inf/nan here; the int cast then
                # yields garbage, but `act` masks those points out.
                ix = np.floor((xv - x0) * sx).astype(np.int64)
                iy = np.floor((yv - y0) * sy).astype(np.int64)

                m = act & (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
                if m.any():
                    buf.append((band[m] * H + iy[m]) * W + ix[m])
                    buf_n += buf[-1].size

            if buf_n > 2_000_000:
                flush(hist, buf)
                buf = []
                buf_n = 0

            left -= 1
            step += 1
            if step % 8 == 0:
                keep = left > 0
                c = c[keep]
                z = z[keep]
                left = left[keep]
                band = band[keep]

    flush(hist, buf)


def worker(job):
    seed, n_samples, opts = job

    rng = np.random.default_rng(seed)
    hist = np.zeros((3, opts['H'], opts['W']), np.uint32)
    bands = opts['bands']
    lo_min = bands[0][0]
    hi_max = bands[-1][1]

    done = 0
    while done < n_samples:
        nb = int(min(300_000, n_samples - done))
        done += nb

        # upper half plane only; splat() mirrors every orbit across the
        # real axis, which doubles the effective sample count for free.
        cr = rng.uniform(-2.1, 0.7, nb)
        ci = rng.uniform(0.0, 1.3, nb)

        # points inside the main cardioid or the period-2 bulb never
        # escape; reject them before paying for max_iter iterations.
        q = (cr - 0.25) ** 2 + ci ** 2
        skip = q * (q + (cr - 0.25)) < 0.25 * ci ** 2
        skip |= (cr + 1.0) ** 2 + ci ** 2 < 0.0625

        c = cr[~skip] + 1j * ci[~skip]
        n = escape_iters(c, hi_max)

        band = np.full(c.size, -1, np.int64)
        for bi, (lo, hi) in enumerate(bands):
            band[(n >= lo) & (n < hi)] = bi

        sel = band >= 0
        if sel.any():
            splat(hist, c[sel], n[sel], band[sel], opts['view'])

    return hist


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', required=True, help='output .npy path')
    ap.add_argument('--width', type=int, required=True)
    ap.add_argument('--height', type=int, required=True)
    ap.add_argument('--center', default='-0.45,0',
                    help='view center on the complex plane: re,im')
    ap.add_argument('--span', type=float, default=3.6,
                    help='view width on the complex plane')
    ap.add_argument('--rot', action='store_true',
                    help='rotate 90 degrees: real axis becomes vertical')
    ap.add_argument('--samples', type=float, default=2e7,
                    help='total c samples across all processes')
    ap.add_argument('--bands', default='20:150,150:1500,1500:5000',
                    help='escape-time bands as lo:hi,lo:hi,lo:hi')
    ap.add_argument('--procs', type=int, default=mp.cpu_count())
    ap.add_argument('--seed', type=int, default=1234)
    a = ap.parse_args()

    bands = parse_bands(a.bands)
    assert len(bands) == 3

    cx, cy = (float(v) for v in a.center.split(','))
    xspan = a.span
    yspan = xspan * a.height / a.width

    if a.rot:
        x0, y0 = cy - xspan / 2, cx - yspan / 2
    else:
        x0, y0 = cx - xspan / 2, cy - yspan / 2

    view = (x0, y0, a.width / xspan, a.height / yspan,
            a.width, a.height, a.rot)
    opts = {'W': a.width, 'H': a.height, 'bands': bands, 'view': view}

    per = int(a.samples / a.procs) + 1
    jobs = [(a.seed + i, per, opts) for i in range(a.procs)]

    t0 = time.time()
    with mp.Pool(a.procs) as pool:
        hists = pool.map(worker, jobs)

    total = np.zeros((3, a.height, a.width), np.uint64)
    for h in hists:
        total += h
    total = np.minimum(total, np.iinfo(np.uint32).max).astype(np.uint32)

    np.save(a.out, total)

    el = time.time() - t0
    for bi, (lo, hi) in enumerate(bands):
        h = total[bi]
        nz = (h > 0).mean() * 100
        print(f'band {lo}:{hi}  max={h.max()}  mean={h.mean():.2f}  '
              f'coverage={nz:.1f}%')
    print(f'{a.out}: {el:.1f}s, {a.samples:.0f} samples')


if __name__ == '__main__':
    main()
