# Instructions for the AI that writes these posters

A poster is one YAML text file in `posters/`. `poster.py` turns it into a print-ready A3 PDF.
You write and edit only that text file. You never draw, never write HTML or CSS, never generate an image.

## Changing an existing poster
1. Find the block that was named (`id`). Change only those lines. Do not reformat or reword anything else.
2. Run `uv run poster.py posters/NAME.yaml --only BLOCK`.
3. `FAIL` or `CHECK` lines tell you what to fix: shorten the text first, then `formula_size`, then `height`.
   `height` changes move all blocks below, so ask before changing it.
4. Look at `out/NAME_preview.png`. Report what changed. After the user agrees, raise `version` and run `--accept`.

## Writing a new poster
1. Agree with the user on the story first: one sentence for the goal, 3 to 5 steps that build on each other, one closing sentence.
2. Copy `posters/activations_en.yaml` (function graphs, problem block) or `posters/optimizers.yaml` (optimizer paths) and replace the content.
3. Build, read the checks, fix, look at the preview, repeat.

## File format
```yaml
poster:
  title: Short and big        # 25 characters at most, else set title_size (pt, default 57)
  tagline: second line in swash type
  color: navy                 # blue green yellow purple pink teal orange navy
  lang: de
  version: 1.0                # shown in the corner; raise it with every accepted change (1.1, 1.2, ...)
  created: 2026-12-17         # date of creation, YYYY-MM-DD, never changes afterwards
  footer: small print         # optional
  note_width: 41              # optional, mm, default 45.5; a smaller value gives long formulas more room
blocks:                       # from top to bottom, heights in mm
  - {id: lowercase, type: ..., height: 40, ...}
```
| type | fields | usual height |
|---|---|---|
| `intro` | `text`, optional `path_label` and `path` (list of `{text, color}`) | 21 |
| `legend` | `title`, `items` as `'symbol \| meaning'`, optional `footnote` | 29 |
| `step` | `number`, `title`, `subtitle`, `color`, `formulas`, `notes`, optional `plot`, `points`, `parameters`, `formula_size` | 40 to 62 |
| `problem` | `title`, `chain` (3 to 4 causes), `fixes` (3 to 4 short ways out), optional `chain_label`, `fixes_label`, `cures` (see below). Put it after the step that causes the problem | 33, with `cures` 97 |
| `banner` | `text`, one sentence to remember | 12 |
| `table` | `title`, `columns`, `widths`, `rows` as `{color, cells}` | 43 |

All heights, gaps and margins must fit 420 mm. The tool tells you how much is left or too much.

**Text:** `**bold**`, `*italic*`, LaTeX between `$...$`. Greek letters and indices always inside `$...$`.
Use single quotes around text that holds a colon, a backslash or a brace.

**Arrows:** tag a part of a formula with `\mark{name}{...}` and add `- {to: name, text: '...'}` under `notes`.
The arrow finds its way to that part. Order the notes from top to bottom like the formulas. If an arrow crosses a formula,
mark a part further right (in `cases`, mark the condition such as `z > 0`), change the order, or set `side: top`, `bottom` or `right`.
`at: 0.2` moves the tip along that side without touching the highlight: 0 to 1, from left to right on `top` and `bottom`, from top to bottom on `right`.

**Cures** are up to five cards side by side inside a `problem` block, for variants that solve the same problem:
`{title, subtitle, text, formula, gradient, plot}`. `text` fits in 2 short lines. `formula` holds exactly one `\mark{diff}{...}`
around the part that makes this variant different; the arrow points there. Write `f = ...` without `(z)`, the cards are 53 mm wide.
In a curve plot, `ghost: 'max(0, z)'` adds a white reference curve.

**Plots** are computed, never drawn:
- `{type: curve, f: '1/(1+exp(-z))', df: '...', x: [-5, 5], y: [-0.25, 1.25]}` draws f solid and df dashed. The variable may be called x or z; `x: [...]` and `y: [...]` are the ranges of the axes.
- `{type: softmax, z: [2, 1, 0.1]}` shows scores and their shares as bars.
- `{method: sgd, eta: 0.155, steps: 22}` shows an optimizer path (also momentum, nesterov, rmsprop, adam).
- A new kind of plot is a small function in `engine/plots.py`. Ask the user first.

## Style
- It is a poster, not a cheat sheet. A note has at most 3 short lines, a point at most 2. Cut before you shrink.
- Every note explains one part of one formula in plain words: what it does, not what it is called.
- Use everyday pictures (walk, memory, look ahead, brake) and keep them consistent within a poster.
- Say each thing once.

## Facts
- Check every formula against a primary source (paper, standard, library documentation) and name the source to the user.
- Variables italic, functions and units upright, following DIN EN ISO 80000-2.
- Vectors and matrices always bold italic: `\boldsymbol{\theta}`, `\boldsymbol{w}^{\mathrm{T}}\boldsymbol{x}`. Their components are scalars and stay regular: `p_k`, `z_j`.
  The iteration step is always `k`, raised and in parentheses: `\boldsymbol{g}^{(k)}`, `\boldsymbol{\theta}^{(k+1)}`. A real power has no
  parentheses (`\beta_1^k`), and a squared step quantity gets its own pair: `(\boldsymbol{g}^{(k)})^2`. A lowered `k` is a class or component (`p_k`).
  Decide for every symbol whether it is a vector before writing, and treat it the same in formulas, notes, legend and table.
- Never invent typical values. If sources differ, give the range.

## Off limits unless the user asks for it
`engine/` and `poster.py` define the look of all posters.
