# Each wallpaper is a recipe: a pair of <name>_render / <name>_tone
# variable definitions plus an entry in RECIPES. `make <name>` renders
# one 4K histogram into hist/ (cached; delete it to force a re-render)
# and tones it into out/<name>-<size>.png for every size in SIZES.
#
# Renders reproduce exactly under two conditions: --procs matches (the
# RNG stream is split per process) and the numpy version matches the one
# in requirements.txt. Otherwise the structure is identical and only the
# grain differs.

SIZES := 3840x2160 2560x1440 1920x1080

wide-abyss_render := --center=-0.45,0 --span 3.6 --samples 1e9 --seed 4242 --procs 24
wide-abyss_tone   := --palette abyss --gamma 1.4 --black 0.05

RECIPES := wide-abyss

.PHONY: all clean $(RECIPES)
.DELETE_ON_ERROR:
.SECONDARY:

all: $(RECIPES)

$(RECIPES): %: out/%-3840x2160.png out/%-2560x1440.png out/%-1920x1080.png

hist/%.npy: nebulabrot.py
	@mkdir -p hist
	python3 nebulabrot.py --out $@ --width 3840 --height 2160 $($*_render)

out/%-3840x2160.png: hist/%.npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone)

out/%-2560x1440.png: hist/%.npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone) --resize 2560x1440

out/%-1920x1080.png: hist/%.npy tone.py
	@mkdir -p out
	python3 tone.py --hist $< --out $@ $($*_tone) --resize 1920x1080

# drops the cached histograms only; finished wallpapers in out/ stay
clean:
	rm -rf hist
