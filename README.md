# wallpapers

Fractal wallpapers, rendered from scratch. The current engine is a
nebulabrot: random points on the complex plane are iterated through
`z = z^2 + c`, and every escaping orbit is traced into one of three
histograms by how long it took to escape. Splitting by escape time and
mapping the three histograms to color is what produces the gas-cloud
look.

## Requirements

- Python 3 with numpy (pinned in `requirements.txt`; the pin records
  the version the shipped renders were made with)
- ImageMagick (`magick`, for PNG encoding and resizing)
- GNU make

## Usage

```
make cobalt-bloom  # one wallpaper, all sizes
make all           # every recipe
make clean         # drop cached histograms; finished wallpapers stay
```

Each recipe renders one 4K histogram into `hist/` and tones it into
`out/<name>-<size>.png` for every size in `SIZES` (4K, 1440p, 1080p).
The histogram is the expensive part (minutes); it is cached and shared
between recipes, so tone tweaks re-run in seconds. Finished wallpapers
in `out/` are committed; `hist/` is disposable and ignored by git,
since a composition's seed regenerates it exactly.

## Recipes

A composition (`<comp>_render`) picks a framing on the complex plane
and owns one cached histogram. A recipe pairs a composition with a
look: `<name>_hist` names the composition, `<name>_tone` picks the
palette. Several recipes can share one composition, which is how the
same framing ships in more than one palette without re-rendering:

```make
veil_render := --center=-0.56,0.64 --span 0.9 $(COMMON) $(DEEP)

cobalt-veil_hist := veil
cobalt-veil_tone := --palette cobalt $(FILAMENT)

RECIPES := cobalt-veil
```

`<comp>_render` goes to `nebulabrot.py`, which picks the framing:

- `--center`, `--span`: where on the complex plane the view sits and
  how wide it is; height follows from the aspect ratio.
- `--rot`: rotate 90 degrees, so the real axis runs vertically.
- `--bands`: the three escape-time ranges (shallow, mid, deep).
- `--samples`, `--seed`: how many random points to throw and where the
  random stream starts.

`<name>_tone` goes to `tone.py`, which picks the look:

- `--palette`: mix palettes blend the three bands into RGB: `classic`
  (blue/white), `ember` (fire), `violet` (purple/magenta). Ramp
  palettes map a weighted band sum through color stops instead, for
  single-hue looks on a themed base color that is never pure black:
  `cobalt` (deep blue), `magma` (maroon/orange).
- `--gamma`: brightness lift; lower is darker.
- `--black`: black point; values below it crush to the base color.
- `--percentile`: which histogram count maps to full brightness.
- `--weights`: ramp palettes only; how much each band contributes.
  Deep-heavy weights favor fine filaments over broad glow.

## Reproducibility

The fractal's structure comes from the framing parameters alone; the
seed only fixes the sampling noise, i.e. the exact grain. A render
reproduces bit-for-bit under two conditions:

- `--procs` matches, because the random stream is split per process.
- The numpy version matches `requirements.txt`; numpy does not
  guarantee identical random streams across versions.

If either differs, the image is the same picture with different grain.
