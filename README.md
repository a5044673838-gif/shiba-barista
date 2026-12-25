# shiba-barista

[![make.fun · u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/c/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/a5044673838-gif/shiba-barista/rank.svg)](https://make.fun/c/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/a5044673838-gif/shiba-barista/reward.svg)](https://make.fun/c/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

A focused Shiba Inu barista — cap, bow tie, teal apron, tongue out in
concentration — carefully pouring a thin stream of steamed milk from a steel
pitcher into a big ceramic cup, finishing a heart-and-rosetta latte art
pattern. Warm café behind: arched window, chalk menu board, bean jars,
hanging lamps, bunting, croissants on the counter.

The picture is drawn entirely by code: `main.py` hand-rasterises flat shapes
into an RGB buffer at 2x supersampling (Python 3 standard library only, no
image assets) and encodes the PNG with `zlib`/`struct`.

Competition: https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` (falling back to `./entry.png`), a 1024x1024 PNG.
