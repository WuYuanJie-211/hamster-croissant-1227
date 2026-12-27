# Hamster vs. Croissant: The Wordless Rescue

[![make.fun](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![rank](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/WuYuanJie-211/hamster-croissant-1227/rank.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![reward](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/WuYuanJie-211/hamster-croissant-1227/reward.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)

A tiny determined hamster hauls a giant croissant across a cozy kitchen
counter with a rope — no words needed. Sweat drops, gritted teeth, a
fluttering scarf, flour footprints, a knocked-over cup, and a little
nest with a heart waiting at the far end tell the whole rescue story.

## How it works

`main.py` draws the scene with nothing but the Python standard library
(`math`, `os`, `struct`, `zlib`): scanline-filled ellipses (including
rotated ones, solved as quadratics), polygons, and thick strokes on a
2048x2048 canvas, box-downsampled to a 1024x1024 PNG for clean edges.
The croissant is one union silhouette with per-segment shading and
flaky ridge arcs; the hamster is drawn through a uniform scale
transform so it stays tiny against the pastry.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (1024x1024, mode 0644), falling back to
`./output/entry.png` when `/output` is unavailable. Runs in about a
second.

## Design notes

- Wordless by construction: the clock has dots instead of numerals,
  the jars have blank labels, and every gag is visual — strain lines,
  friction marks under the feet, a tipped cup in the drag path.
- Composition is built for thumbnail size: one huge golden mass on
  the right, one small orange hero on the left, a single diagonal
  rope connecting them, warm saturated color on a bright ground.
- The kitchen stays busy but quiet — window, bunting, shelf jars,
  lamp, tiles, cabinets — so the counter reads cozy without stealing
  the joke.

## License

MIT — see `LICENSE`.
