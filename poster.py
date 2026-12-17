"""Poster processor: text file in, print-ready A3 PDF out.

  uv run poster.py posters/optimizers.yaml                  build, check, report changed blocks
  uv run poster.py posters/optimizers.yaml --only adam      fail if any other block changed
  uv run poster.py posters/optimizers.yaml --accept         make this state the new reference
"""
import argparse, html, json, re, shutil, sys, tempfile
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import yaml
from PIL import Image
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter, PageObject, Transformation

ROOT = Path(__file__).parent.resolve()
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
import plots  # noqa: E402

PPI = 130
REQUIRED = {"intro": ["text"], "legend": ["title", "items"], "banner": ["text"], "table": ["columns", "rows"],
            "step": ["number", "title", "subtitle", "formulas", "notes"], "problem": ["title", "chain"]}


class PosterError(Exception):
    pass


# ---------- text to HTML ----------
def md(s, where=""):
    """**bold**, *italic* and $LaTeX$ to HTML."""
    out = []
    for i, part in enumerate(re.split(r"(?<!\\)\$", str(s))):
        if i % 2:
            out.append(r"\(" + html.escape(part) + r"\)")
            continue
        if re.search(r"[\u0370-\u03ff_^\\]", part):
            raise PosterError(f"{where}: write formulas between $...$ ('{part.strip()[:40]}')")
        part = re.sub(r"(\w+(?:-\w+)+)", r"<nobr>\1</nobr>", html.escape(part))   # never break at a hyphen
        part = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", part) if part.count("**") % 2 == 0 else part
        out.append(re.sub(r"\*(.+?)\*", r"<em>\1</em>", part))
    if len(out) % 2 == 0:
        raise PosterError(f"{where}: a $ is missing ('{s}')")
    s = "".join(out)                       # bold may span a formula
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def shape(key, **o):
    return f"data-key=\"{key}\" data-shape='{json.dumps(o)}'"


def pair(s, where):
    if "|" not in s:
        raise PosterError(f"{where}: expected 'symbol | text', got '{s}'")
    return [x.strip() for x in s.split("|", 1)]


def b_intro(b, i, c, T):
    h = f'<div class="text" {shape(i + ".text", fill=T["navy"]["light"], line=T["navy"]["mid"], r=5, amp=.5)}><div>{md(b["text"], i)}</div></div>'
    if "path" in b:
        chips = "".join(f'<div class="chip" style="color:{T[p["color"]]["deep"]}" {shape(f"{i}.chip{k}", fill=T[p["color"]]["mid"], r=3, amp=.35)}>{md(p["text"], i)}</div>'
                        for k, p in enumerate(b["path"]))
        h += (f'<div class="path"><div class="lab swash" data-deep="{T["purple"]["deep"]}" style="color:{T["purple"]["deep"]}"><span>{md(b.get("path_label", ""), i)}</span></div>'
              f'<div class="chips">{chips}</div></div>')
    return h


def b_legend(b, i, c, T):
    items = "".join('<div class="item"><span class="sym">{}</span><span>{}</span></div>'.format(*[md(x, i) for x in pair(s, i)]) for s in b["items"])
    foot = f'<div class="foot swash" style="color:{c["deep"]}">{md(b["footnote"], i)}</div>' if "footnote" in b else ""
    return f'<div class="head" {shape(i + ".head", fill=c["deep"], r=5, amp=.6)}>{md(b["title"], i)}</div><div class="body"><div class="items">{items}</div>{foot}</div>'


def b_step(b, i, c, T):
    marks = set(re.findall(r"\\mark\{(\w+)\}", " ".join(b["formulas"])))
    for n in b["notes"]:
        if n["to"] not in marks:
            raise PosterError(f"{i}: note points to '{n['to']}', but the formulas only mark {sorted(marks)}")
        if n.get("side", "right") not in ("top", "bottom", "right"):
            raise PosterError(f"{i}: 'side' of note '{n['to']}' must be top, bottom or right")
        if not re.fullmatch(r"0|1|0?\.\d+|1\.0+", n.get("at", "0")):
            raise PosterError(f"{i}: 'at' of note '{n['to']}' must be a number from 0 to 1")
    unused = marks - {n["to"] for n in b["notes"]}
    if unused:
        raise PosterError(f"{i}: marked but never explained: {sorted(unused)}")
    forms = "".join("<div>\\(\\displaystyle " + html.escape(re.sub(r"\\mark\{(\w+)\}", lambda m: f"\\cssId{{{i}--{m[1]}}}", f)) + "\\)</div>" for f in b["formulas"])
    notes = "".join(f'<div class="note" data-to="{n["to"]}" data-side="{n.get("side", "")}" data-at="{n.get("at", "")}" {shape(f"{i}.note." + n["to"], fill="#FFFFFF", line=c["deep"], lw=.9, r=2.2, amp=.3)}>{md(n["text"], i)}</div>' for n in b["notes"])
    size = f' style="font-size:{float(b["formula_size"])}pt"' if "formula_size" in b else ""
    small = f' style="font-size:{17.5 * 9.2 / len(b["title"]):.1f}pt"' if len(b["title"]) > 9 else ""
    h = (f'<div class="tile" {shape(i + ".tile", fill=c["mid"], r=3, amp=.6)}><div class="name" {shape(i + ".name", fill=c["deep"], r=3, amp=.6)}>'
         f'<div class="no" style="color:{c["deep"]}" {shape(i + ".no", fill=c["light"], r=6, amp=.35)}>{b["number"]}</div><h2{small}>{md(b["title"], i)}</h2></div>'
         f'<div class="sub swash"{" style=padding-bottom:2.4mm" if float(b["height"]) < 40 else ""}><span>{md(b["subtitle"], i)}</span></div></div>'
         f'<div class="math"><div class="formulas"{size} {shape(i + ".formulas", fill=c["light"], r=3, amp=.7)}>{forms}</div><div class="notes">{notes}</div></div>')
    if "plot" in b:
        h += '<div class="plot">'
        w = 34
        hh = float(b["height"]) - 5.2
        h += f'<div class="map" data-key="{i}.map"><svg style="position:absolute;inset:0;width:100%;height:100%" viewBox="0 0 {w} {hh:.2f}" preserveAspectRatio="none"><g>{plots.svg(b["plot"], w, hh, c)}</g></svg></div></div>'
    h += '<div class="side"><div class="points">'
    for k, sign in (("use", "M1.5 2.8H4M3 1.7L4.1 2.8L3 3.9"), ("plus", "M1.5 2.8H4.1M2.8 1.5V4.1"), ("minus", "M1.5 2.8H4.1")):
        if k in b.get("points", {}):
            fill = {"use": c["deep"], "plus": "#2F8F5B", "minus": "#C4473A"}[k]
            h += f'<div class="pt"><i {shape(f"{i}.{k}", fill=fill, r=2.8, amp=.22)}><svg viewBox="0 0 5.6 5.6"><path d="{sign}"/></svg></i><span>{md(b["points"][k], i)}</span></div>'
    h += '</div><div class="params">'
    for k, s in enumerate(b.get("parameters", [])):
        a, t = pair(s, i)
        h += f'<div class="param" {shape(f"{i}.param{k}", fill=c["mid"], r=3, amp=.25)}><span class="sym">{md(a, i)}</span><span>{md(t, i)}</span></div>'
    return h + "</div></div>"


TICK = '<svg viewBox="0 0 5.6 5.6"><path d="M1.5 2.9L2.5 3.9L4.2 1.8"/></svg>'


def b_problem(b, i, c, T):
    """A problem as a chain of causes, then the ways out: as short points (fixes) or as cards with formula and graph (cures)."""
    sign = f'<svg viewBox="0 0 10 9"><path d="M5 1L9.2 8.1H.8Z" fill="#fff" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/><path d="M5 3.3V5.6M5 7V7.05" stroke="{c["deep"]}" stroke-width="1.1" stroke-linecap="round"/></svg>'
    tile = f'<div class="tile" {shape(i + ".tile", fill=c["deep"], r=3, amp=.6)}>{sign}<h2>{md(b["title"], i)}</h2></div>'
    links = "".join(f'<div class="link" {shape(f"{i}.link{k}", fill="#FFFFFF", line=c["deep"], lw=.9, r=2.2, amp=.3)}><span>{md(x, i)}</span></div>' for k, x in enumerate(b["chain"]))
    chain = f'<div class="chain" style="grid-template-columns:repeat({len(b["chain"])},1fr)">{links}</div>'
    fix = lambda k, x: f'<div class="fix"><i {shape(f"{i}.fix{k}", fill="#2F8F5B", r=2.8, amp=.22)}>{TICK}</i><span>{md(x, i)}</span></div>'
    fixes = "".join(fix(k, x) for k, x in enumerate(b.get("fixes", [])))
    lab = lambda t, col: f'<div class="label swash" style="color:{col}">{md(t, i)}</div>'
    if "cures" not in b:
        return (f'{tile}<div class="rows"><div class="row">{lab(b.get("chain_label", "What happens"), c["deep"])}{chain}</div>'
                f'<div class="row">{lab(b.get("fixes_label", "Ways out"), "#23744A")}<div class="fixes" style="grid-template-columns:repeat({len(b.get("fixes", []))},1fr)">{fixes}</div></div></div>')
    cards, n = "", len(b["cures"])
    W = (281 - 5.6 - 2.6 * (n - 1)) / n
    for q in b["cures"]:
        k, g = re.sub(r"\W", "", q["title"]).lower(), T[q.get("color", b.get("cure_color", "yellow"))]
        marks = re.findall(r"\\mark\{(\w+)\}", q["formula"])
        if len(marks) != 1:
            raise PosterError(f"{i}: the formula of '{q['title']}' needs exactly one \\mark{{name}}{{...}}, found {len(marks)}")
        form = html.escape(re.sub(r"\\mark\{(\w+)\}", lambda m: f"\\cssId{{{i}--{k}}}", q["formula"]).replace(r"\begin{cases}", r"\left\{\begin{array}{@{\,}l@{\hskip .6em}l@{}}").replace(r"\end{cases}", r"\end{array}\right."))
        hh = float(b.get("plot_height", 14))
        cards += (f'<div class="card" data-id="{i}--{k}" data-deep="{g["deep"]}" data-mid="{g["mid"]}" {shape(f"{i}.{k}", fill=g["wash"], line=g["deep"], lw=.9, r=3, amp=.4)}>'
                  f'<div class="cname" {shape(f"{i}.{k}.name", fill=g["deep"], r=3, amp=.4)}>{md(q["title"], i)}</div><div class="csub swash" style="color:{g["deep"]}">{md(q["subtitle"], i)}</div>'
                  f'<div class="cmap map" data-key="{i}.{k}.map" style="height:{hh}mm"><svg style="position:absolute;inset:0;width:100%;height:100%" viewBox="0 0 {W - 4:.2f} {hh}" preserveAspectRatio="none"><g>{plots.svg(q["plot"], round(W - 4, 2), hh, g)}</g></svg></div>'
                  f'<div class="cnote" {shape(f"{i}.{k}.note", fill="#FFFFFF", line=g["deep"], lw=.8, r=2.2, amp=.3)}><span>{md(q["text"], i)}</span></div>'
                  f'<div class="cform">\\(\\displaystyle {form}\\)</div>'
                  f'<div class="cgrad" {shape(f"{i}.{k}.grad", fill=g["mid"], r=3, amp=.3)}><span>{md(q["gradient"], i)}</span></div></div>')
    return (f'<div class="top">{tile}{chain}</div><div class="mid">{lab(b.get("fixes_label", "Ways out"), "#23744A")}'
            f'<div class="also"><b>{md(b.get("also_label", "Also helps:"), i)}</b>{fixes}</div></div>'
            f'<div class="cards" style="grid-template-columns:repeat({n},1fr)">{cards}</div>')


def b_banner(b, i, c, T):
    return f'<span class="swash" style="color:{c["deep"]};font-weight:800">{md(b["text"], i)}</span>'


def b_table(b, i, c, T):
    n = len(b["columns"])
    at = lambda r, k: f"grid-row:{r};grid-column:{k + 1}"
    h = "".join(f'<div class="c h" style="{at(1, k)};color:{c["deep"]}">{md(x, i)}</div>' for k, x in enumerate(b["columns"]))
    for r, row in enumerate(b["rows"]):
        if len(row["cells"]) != n:
            raise PosterError(f"{i}: row {r + 1} has {len(row['cells'])} cells, expected {n}")
        rc = T[row["color"]]
        h += f'<div style="grid-column:1/-1;grid-row:{r + 2};margin:.4mm 0" {shape(f"{i}.band{r}", fill=rc["wash"], line=rc["mid"], lw=.7, r=2.2, amp=.3)}></div>'
        h += f'<div class="c k" style="{at(r + 2, 0)};color:{rc["deep"]};margin:.4mm 1mm .4mm 0" {shape(f"{i}.key{r}", fill=rc["mid"], r=2.2, amp=.3)}>{md(row["cells"][0], i)}</div>'
        h += "".join(f'<div class="c" style="{at(r + 2, k)}"><span>{md(x, i)}</span></div>' for k, x in enumerate(row["cells"]) if k)
    cols = " ".join(f"minmax(0,{float(w)}fr)" for w in b.get("widths", [1] * n))
    return (f'<div class="head" {shape(i + ".head", fill=c["deep"], r=5, amp=.7)}>{md(b.get("title", ""), i)}</div>'
            f'<div class="grid" style="grid-template-columns:{cols};grid-template-rows:10.5mm repeat({len(b["rows"])},1fr)">{h}</div>')


# ---------- page ----------
def load(path):
    try:
        d = yaml.load(path.read_text("utf-8"), Loader=yaml.BaseLoader)   # everything stays text, "no" is not False
    except yaml.YAMLError as e:
        raise PosterError(f"the text file is not valid YAML: {e}")
    for k, ex in (("title", "Activation Functions"), ("version", "1.0"), ("created", "2026-12-17")):
        if k not in d["poster"]:
            raise PosterError(f"poster: '{k}' is missing, add for example '{k}: {ex}'")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", d["poster"]["created"]):
        raise PosterError("poster: write 'created' as YYYY-MM-DD, for example 2026-12-17")
    seen = set()
    for b in d["blocks"]:
        i = b.get("id", "?")
        if i in seen or not re.fullmatch(r"[a-z][a-z0-9]*", i):
            raise PosterError(f"block id '{i}' must be unique and use only a-z and 0-9")
        seen.add(i)
        if b.get("type") not in REQUIRED:
            raise PosterError(f"{i}: unknown type '{b.get('type')}', allowed: {', '.join(REQUIRED)}")
        for k in REQUIRED[b["type"]] + ["height"]:
            if k not in b:
                raise PosterError(f"{i}: '{k}' is missing")
    return d


def page(d):
    theme = yaml.safe_load((ENGINE / "theme.yaml").read_text("utf-8"))
    P, T, p = theme["page"], theme["colors"], d["poster"]
    m, W, y = P["margin"], P["width"] - 2 * P["margin"], P["margin"]
    frames, out = {}, []

    def block(i, cls, h, inner, attrs="", style=""):
        nonlocal y
        frames[i] = dict(x=m, y=y, w=W, h=h)
        out.append(f'<section id="{i}" class="block {cls}" style="left:{m}mm;top:{y:.2f}mm;width:{W}mm;height:{h}mm;{style}" {attrs}>{inner}</section>')
        y += h + P["gap"]

    c = T[p.get("color", "navy")]
    size = f' style="font-size:{float(p["title_size"])}pt"' if "title_size" in p else ""
    tag = f'<div class="swash" style="color:{T["yellow"]["mid"]}">{md(p["tagline"], "title")}</div>' if "tagline" in p else ""
    block("title", "title", P["title_height"], f'<h1{size}>{md(p["title"], "title")}</h1>{tag}', shape("title", fill=c["deep"], r=6, amp=1.1))
    for b in d["blocks"]:
        i, t = b["id"], b["type"]
        if b.get("color", "navy") not in T:
            raise PosterError(f"{i}: unknown colour '{b['color']}', allowed: {', '.join(T)}")
        c = T[b.get("color", "navy")]
        bg = {"legend": shape(i, fill=c["wash"], line=c["mid"], r=5, amp=.6), "step": shape(i, fill=c["wash"], line=c["deep"], r=5, amp=.6, lw=1.2), "problem": shape(i, fill=c["wash"], line=c["deep"], r=5, amp=.6, lw=1.2),
              "banner": shape(i, fill=c["light"], line=c["deep"], r=4, amp=.6, lw=1.2)}.get(t, "")
        block(i, t + (" noplot" if t == "step" and "plot" not in b else " cured" if "cures" in b else ""), float(b["height"]), globals()["b_" + t](b, i, c, T), f'{bg} data-deep="{c["deep"]}" data-mid="{c["mid"]}"',
              f"left:{m + 34}mm;width:{W - 68}mm;margin:0;" if t == "banner" else "")
    if "footer" in p:
        out.append(f'<div class="foot-line" style="top:{y - 1.6:.2f}mm">{md(p["footer"], "footer")}</div>')
        frames["footer"] = dict(x=m, y=y, w=W, h=2.8)
        y += 2.8 + P["gap"]
    by = {"de": "Erstellt von"}.get(p.get("lang", "en"), "Created by")
    author = p.get("author", theme["author"])
    out.append(f'<div class="imprint">Version {html.escape(p["version"])} · {p["created"]} · {by} {html.escape(author)}</div>')
    used = y - P["gap"] + m
    frames = {"imprint": dict(x=P["width"] / 2, y=413.8, w=P["width"] / 2 - m, h=0)} | frames   # first, so the footer is not blamed
    if used > P["height"] + .01:
        raise PosterError(f"blocks need {used:.1f} mm, the page has {P['height']} mm: reduce some 'height' by {used - P['height']:.1f} mm in total")
    notes = f' style="--notes:{float(p["note_width"])}mm"' if "note_width" in p else ""
    v = "vendor"
    cfg = ("MathJax={loader:{load:['[tex]/html'],paths:{mathjax:'%s/mathjax','mathjax-bonum':'%s/mathjax-bonum'}},tex:{inlineMath:[['\\\\(','\\\\)']],packages:{'[+]':['html'],'[-]':['noundefined','noerrors']}},"
           "svg:{fontCache:'none',linebreaks:{inline:false}},options:{menuOptions:{settings:{enrich:false,speech:false,braille:false,assistiveMml:false}},renderActions:{attachSpeech:[],enrich:[],complexity:[]},enableMenu:false,enableSpeech:false,enableBraille:false,enableEnrichment:false,enableComplexity:false,enableExplorer:false}}") % (v, v)
    doc = (f'<!doctype html><html lang="{p.get("lang", "en")}"><meta charset="utf-8"><title>{html.escape(p["title"])}</title><link rel="stylesheet" href="theme.css">'
           f'<body style="--ink:{theme["ink"]}"><div id="page"{notes} data-wobble="{theme["wobble"]}" data-line="{theme["line"]}"><svg id="back" viewBox="0 0 297 420"></svg>{"".join(out)}<svg id="front" viewBox="0 0 297 420"></svg></div>'
           f'<script>{cfg}</script><script src="{v}/mathjax-bonum/tex-mml-svg-mathjax-bonum.js"></script><script src="draw.js"></script></html>')
    return doc, frames, P["height"] - used


def render(doc, pdf):
    tmp = ENGINE / "_page.html"
    tmp.write_text(doc, "utf-8")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")
    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch()
        except Exception:
            br = pw.chromium.launch(executable_path=chrome)
        pg = br.new_page(viewport={"width": 1123, "height": 1588})
        pg.emulate_media(media="print")
        pg.goto(tmp.as_uri())
        pg.evaluate("async () => { await Promise.race([MathJax.startup.promise, new Promise((_, no) => setTimeout(() => no('formula renderer timed out'), 20000))]); await document.fonts.ready; await Promise.all([...document.fonts].map(f => f.load())); }")
        problems = pg.evaluate("drawPoster()")
        pg.pdf(path=str(pdf), width="297mm", height="420mm", print_background=True, prefer_css_page_size=True)
        br.close()
    tmp.unlink()
    n = len(PdfReader(pdf).pages)
    return problems + ([f"PDF has {n} pages instead of 1"] if n != 1 else [])


def two_a4(src, dst, overlap=10, edge=5):
    """Splits A3 portrait into two A4 landscape sheets with overlap; edge = unprintable printer margin."""
    mm = 72 / 25.4
    page0 = PdfReader(src).pages[0]
    s = (2 * (210 - 2 * edge) - overlap) / 420
    w = PdfWriter()
    for k in (0, 1):
        sheet = PageObject.create_blank_page(width=297 * mm, height=210 * mm)
        top = (210 - edge) if k == 0 else (210 - edge) + (210 - 2 * edge) - overlap
        sheet.merge_transformed_page(page0, Transformation().scale(s).translate((297 - 297 * s) / 2 * mm, (top - 420 * s) * mm))
        w.add_page(sheet)
    for sheet in w.pages:
        sheet.compress_content_streams()
    w.compress_identical_objects()
    w.write(dst)


def png(pdf):
    return pdfium.PdfDocument(str(pdf))[0].render(scale=PPI / 72).to_pil().convert("RGB")


def diff(a, b, frames):
    if a.size != b.size:
        return list(frames), 0
    m, k, hit = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).max(axis=2) > 10, PPI / 25.4, []
    for i, f in frames.items():
        s = np.s_[max(0, int((f["y"] - 1.7) * k)):int((f["y"] + f["h"] + 1.7) * k), :]
        if m[s].any():
            hit.append(i)
        m[s] = False
    return hit, int(m.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--only", nargs="*", metavar="BLOCK")
    ap.add_argument("--accept", action="store_true")
    a = ap.parse_args()
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    name = a.file.stem
    try:
        d = load(a.file)
        doc, frames, spare = page(d)
    except PosterError as e:
        sys.exit(f"FAIL  {e}")
    except (KeyError, ValueError, TypeError, SyntaxError, ZeroDivisionError) as e:
        sys.exit(f"FAIL  wrong or missing value in the text file: {type(e).__name__}: {e}")
    pdf = out / f"{name}_A3.pdf"
    problems = render(doc, pdf)
    now = png(pdf)
    now.save(out / f"{name}_preview.png")
    for p in problems:
        print("CHECK", p)
    print(f"INFO  free height left on the page: {spare:.1f} mm")
    ref = a.file.with_suffix(".reference.png")
    if ref.exists():
        hit, outside = diff(Image.open(ref).convert("RGB"), now, frames)
        print(f"DIFF  changed blocks: {', '.join(hit) or 'none'}")
        if a.only is not None and (set(hit) - set(a.only) - {"imprint"} or outside):
            sys.exit(f"FAIL  only {', '.join(a.only)} may change")
    if problems:
        sys.exit("FAIL  fix the CHECK lines first (preview is in out/)")
    if a.accept or not ref.exists():
        now.save(ref)
        print("OK    reference saved")
    two_a4(pdf, out / f"{name}_2xA4.pdf")
    print(f"OK    out/{pdf.name} and out/{name}_2xA4.pdf")


if __name__ == "__main__":
    main()
