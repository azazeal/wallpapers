# A wallpaper is a recipe: <name>_hist names a composition below and
# <name>_tone picks the look. `make <name>` renders the composition's 4K
# histogram into hist/ (cached; delete it to force a re-render) and
# tones it into out/<name>-<size>.png for every size in SIZES. One
# histogram serves any number of palettes.
#
# Renders reproduce exactly under two conditions: --procs matches (the
# RNG stream is split per process) and the numpy version matches the one
# in requirements.txt. Otherwise the structure is identical and only the
# grain differs.

SIZES := 3840x2160 2560x1440 1920x1080

COMMON := --samples 1e9 --seed 4242 --procs 24
DEEP   := --bands 50:500,500:5000,5000:20000

# compositions: framing on the complex plane, one histogram each
bloom_render := --center=-0.45,0 --span 3.6 $(COMMON) $(DEEP)
veil_render := --center=-0.56,0.64 --span 0.9 $(COMMON) $(DEEP)
tide_render := --center=-0.745,0.1 --span 0.5 $(COMMON) $(DEEP)

FILAMENT := --gamma 1.2 --black 0.10 --weights 0.05,0.25,0.70

# recipes: composition + look
cobalt-bloom_hist := bloom
cobalt-bloom_tone := --palette cobalt $(FILAMENT)

magma-bloom_hist := bloom
magma-bloom_tone := --palette magma $(FILAMENT)

cobalt-veil_hist := veil
cobalt-veil_tone := --palette cobalt $(FILAMENT)

magma-veil_hist := veil
magma-veil_tone := --palette magma $(FILAMENT)

cobalt-tide_hist := tide
cobalt-tide_tone := --palette cobalt $(FILAMENT)

magma-tide_hist := tide
magma-tide_tone := --palette magma $(FILAMENT)

RECIPES := cobalt-bloom magma-bloom cobalt-veil magma-veil cobalt-tide magma-tide

.PHONY: all clean $(RECIPES)
.DELETE_ON_ERROR:
.SECONDARY:
.SECONDEXPANSION:

all: $(RECIPES)

$(RECIPES): %: out/%-3840x2160.png out/%-2560x1440.png out/%-1920x1080.png

hist/%.npy: nebulabrot.py
	@mkdir -p hist
	python3 nebulabrot.py --out $@ --width 3840 --height 2160 $($*_render)

out/%-3840x2160.png: hist/$$($$*_hist).npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone)

out/%-2560x1440.png: hist/$$($$*_hist).npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone) --resize 2560x1440

out/%-1920x1080.png: hist/$$($$*_hist).npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone) --resize 1920x1080

# drops the cached histograms only; finished wallpapers in out/ stay
clean:
	rm -rf hist
