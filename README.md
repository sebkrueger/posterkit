# PosterKit

Create lerning poster out of .yaml files on same style base.


    pip install -r requirements.txt
    playwright install chromium
    python poster.py posters/optimizers.yaml

`out/` then holds the A3 PDF, the same poster on two A4 sheets (93 %, 10 mm overlap) and a PNG preview.

| Command | Effect |
|---|---|
| `python poster.py FILE` | build, check the layout, list the blocks that changed |
| `python poster.py FILE --only adam` | same, but fails if any other block changed |
| `python poster.py FILE --accept` | makes the current state the new reference |

| Path | Purpose |
|---|---|
| `posters/*.yaml` | the posters as text, the only files you normally touch |
| `AGENTS.md` | instructions for the AI: file format, arrows, style |
| `engine/theme.yaml` | colours, page measures and edges (`wobble`, `line`) for all posters |
| `engine/theme.css` | fonts and type sizes |
| `engine/draw.js` | box shapes, arrows, layout checks |
| `engine/plots.py` | computed graphics |

Fonts: Caprasimo, Fraunces, Nunito, Playpen Sans (SIL Open Font License). Formulas: MathJax with the Bonum font (Apache License 2.0).
