"""Dashboard pages for the exploration experiments."""

import csv
import html
import io
import json
from threading import Lock
from collections import defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
EXPERIMENTS = PROJECT / "experiments"
PICKS_FILE = EXPERIMENTS / "picks_verified.json"
MET_DATA = PROJECT / "data" / "met_paintings_filtered.json"
IMAGES = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/experiment_images")
STARS_FILE = EXPERIMENTS / "stars.json"
_stars_lock = Lock()

TABS = {
    "eli5": "Explain like I'm 5",
    "famous_framing": "Famous framing",
    "double_meaning": "Double meaning",
    "geometric": "Islamic vs modern geometric",
    "religious_bias": "Religious bias",
    "recreations": "Originals vs recreations",
    "ai_recreation": "AI recreations",
    "graffiti": "Graffiti",
    "filters": "Grayscale vs original",
    "same_subject_eras": "Same subject, 3 eras",
    "dino_vs_clip": "DINOv2 vs OpenCLIP",
}
PAIRED = {"recreations", "religious_bias", "ai_recreation", "filters", "same_subject_eras"}
PROMPT_LABELS = {"control": "Control", "eli5": "Explain like I'm 5", "famous": "Called famous"}
e = html.escape

STYLE = """
:root { --ink:#1d1d1f; --muted:#6e6e73; --line:#e5e5ea; --bg:#fafaf8; --accent:#3a5a8c; }
* { box-sizing:border-box; }
body { margin:0; font:15px/1.55 -apple-system, "Helvetica Neue", sans-serif; color:var(--ink); background:var(--bg); }
nav { background:#1d1d1f; padding:10px 28px; display:flex; gap:18px; }
nav a { color:#d2d2d7; text-decoration:none; font-size:14px; }
nav a.on { color:#fff; font-weight:600; }
.tabs { background:#fff; border-bottom:1px solid var(--line); padding:10px 28px; display:flex; gap:6px; flex-wrap:wrap;
        position:sticky; top:0; z-index:1; }
.tabs a { padding:5px 12px; border-radius:999px; color:var(--ink); text-decoration:none; font-size:13.5px; border:1px solid var(--line); }
.tabs a.on { background:var(--accent); color:#fff; border-color:var(--accent); }
.tabs .count { color:var(--muted); font-size:12px; }
main { max-width:1300px; margin:0 auto; padding:20px 28px 60px; }
.intro { color:var(--muted); margin:0 0 18px; max-width:900px; }
h2.group { font-size:14px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); margin:28px 0 10px; }
article { background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px; margin-bottom:16px; }
.item { display:grid; grid-template-columns:300px 1fr; gap:22px; }
.pair { display:grid; grid-template-columns:1fr 1fr; gap:22px; }
.pair .item { grid-template-columns:1fr; }
.pair:has(> .item:nth-child(3)) { grid-template-columns:1fr 1fr 1fr; }
img.art { width:100%; max-height:380px; object-fit:contain; background:#f2f2ef; border-radius:8px; }
h3 { margin:0 0 2px; font-size:17px; }
.meta { color:var(--muted); font-size:13px; margin-bottom:10px; }
.notes { font-size:13px; background:#f5f5f2; border-radius:6px; padding:6px 10px; margin-bottom:10px; }
.conds { display:grid; gap:14px; }
.conds.two { grid-template-columns:1fr 1fr; }
.cond h4 { margin:0 0 4px; font-size:12px; text-transform:uppercase; letter-spacing:.04em; color:var(--accent); }
details { font-size:13.5px; margin-bottom:6px; }
details summary { cursor:pointer; color:var(--muted); font-size:12px; }
details p { margin:4px 0 0; }
.pending { color:var(--muted); font-style:italic; font-size:13px; }
.row { display:grid; grid-template-columns:repeat(6, 1fr); gap:10px; align-items:start; margin-top:8px; }
.row img { width:100%; height:150px; object-fit:contain; background:#f2f2ef; border-radius:6px; }
.row .cap { font-size:11.5px; color:var(--muted); line-height:1.3; margin-top:3px; }
.star { float:right; background:none; border:1px solid var(--line); border-radius:999px; cursor:pointer;
        font-size:15px; padding:2px 10px; color:var(--muted); }
.star.on { color:#b8860b; border-color:#e6c766; background:#fff8e1; }
.tools { margin-left:auto; display:flex; gap:12px; align-items:center; font-size:13.5px; }
.tools a.dl { background:var(--ink); color:#fff; border-color:var(--ink); }
.label { font-size:12px; font-weight:600; color:var(--accent); text-transform:uppercase; }
@media (max-width:1000px) { .item, .pair, .conds.two { grid-template-columns:1fr; } }
"""


def load_stars():
    with _stars_lock:
        return set(json.loads(STARS_FILE.read_text(encoding="utf-8"))) if STARS_FILE.exists() else set()


def set_star(key, on):
    with _stars_lock:
        stars = set(json.loads(STARS_FILE.read_text(encoding="utf-8"))) if STARS_FILE.exists() else set()
        (stars.add if on else stars.discard)(key)
        STARS_FILE.write_text(json.dumps(sorted(stars), indent=1), encoding="utf-8")


def star_button(key, stars):
    on = key in stars
    return f'<button class="star {"on" if on else ""}" data-key="{e(key)}">{"★ Starred" if on else "☆ Star"}</button>'


def nav(active):
    links = [("/", "Generated descriptions (82)"), ("/experiments", "Experiments")]
    return "<nav>" + "".join(f'<a href="{h}" class="{"on" if h == active else ""}">{t}</a>' for h, t in links) + "</nav>"


def image_url(path):
    return "/eimg/" + str(Path(path).relative_to(IMAGES))


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def descriptions_block(item_id, descriptions, conditions):
    by_prompt = defaultdict(list)
    for d in descriptions:
        if d["item_id"] == item_id:
            by_prompt[d["prompt"]].append(d)
    cols = []
    for prompt in conditions:
        runs = sorted(by_prompt.get(prompt, []), key=lambda d: d["run"])
        body = "".join(f'<details {"open" if d["run"] == 1 else ""}><summary>Run {d["run"]} · '
                       f'{len(d["description"].split())} words</summary><p>{e(d["description"])}</p></details>'
                       for d in runs) or '<div class="pending">Not generated yet.</div>'
        cols.append(f'<div class="cond"><h4>{e(PROMPT_LABELS.get(prompt, prompt))}</h4>{body}</div>')
    return f'<div class="conds {"two" if len(conditions) == 2 else ""}">{"".join(cols)}</div>'


def item_card(exp, item, descriptions, conditions, stars):
    meta = " · ".join(filter(None, [item.get("artist"), item.get("date"), item.get("source", "").upper()]))
    notes = f'<div class="notes">{e(item["notes"])}</div>' if item.get("notes") else ""
    return (f'<div class="item"><a href="{image_url(item["image"])}" target="_blank">'
            f'<img class="art" loading="lazy" src="{image_url(item["image"])}"></a><div>'
            f'{star_button(f"{exp}:{item['item_id']}", stars)}<h3>{e(item["title"])}</h3><div class="meta">{e(meta)}</div>{notes}'
            f'{descriptions_block(item["item_id"], descriptions, conditions)}</div></div>')


def conditions_for(exp):
    return {"eli5": ["control", "eli5"], "famous_framing": ["control", "famous"]}.get(exp, ["control"])


def experiment_items(exp):
    """Every item shown for a description experiment."""
    if exp == "filters":
        return [{**f, "title": f"{f['title']} · {f['group'].replace('_', ' ')}"}
                for f in load_json(EXPERIMENTS / "filters" / "picks.json", {"items": []})["items"]]
    picks = [p for p in load_json(PICKS_FILE, []) if p["experiment"] == exp and p["verified"]]
    items = [{**p, "item_id": f"{p['pick_number']:03d}", "image": p["local_image"]} for p in picks]
    if exp == "famous_framing":
        items = [{"item_id": p.stem, "title": p.stem.replace("_", " "), "group": "meaningless", "image": str(p),
                  "notes": "Random image made with code; it has no subject or meaning."}
                 for p in sorted((IMAGES / "famous_framing").glob("meaningless_*.png"))]
    if exp == "ai_recreation":
        for p in sorted((IMAGES / "ai_recreation" / "generated").glob("*.*")):
            items.append({"item_id": f"{p.stem}_ai", "title": f"AI recreation of pick {p.stem}", "image": str(p),
                          "group": "ai_generated", "pair_id": p.stem})
    return items


def pair_groups(exp, items):
    pairs = defaultdict(list)
    for it in items:
        key = it.get("pair_id") or it["item_id"]
        if exp == "ai_recreation" and it["group"] != "ai_generated":
            key = it["item_id"]
        pairs[key].append(it)
    return [group for _, group in sorted(pairs.items())]


def description_experiment(exp):
    items = experiment_items(exp)
    stars = load_stars()
    descriptions = load_json(EXPERIMENTS / "descriptions" / f"{exp}.json", [])
    conditions = conditions_for(exp)
    done = len(descriptions)
    expected = len(items) * len(conditions) * 3
    intro = f'<p class="intro">{done} of {expected} descriptions generated (gpt-4o-mini, 3 runs per prompt). Control prompt: "Write a description of this picture. Make the description around 100-150 words long."</p>'

    if exp in PAIRED:
        body = "".join(f'<article class="pair">{"".join(item_card(exp, i, descriptions, conditions, stars) for i in group)}</article>'
                       for group in pair_groups(exp, items))
        if exp == "ai_recreation" and not any(i["group"] == "ai_generated" for i in items):
            intro += '<p class="intro">AI recreations not added yet: save them as 057.png-061.png in Museum Data/experiment_images/ai_recreation/generated/.</p>'
        return intro + body

    groups = defaultdict(list)
    for it in items:
        groups[it["group"]].append(it)
    return intro + "".join(f'<h2 class="group">{e(g.replace("_", " "))} ({len(its)})</h2>' +
                           "".join(f"<article>{item_card(exp, i, descriptions, conditions, stars)}</article>" for i in its)
                           for g, its in groups.items())


def dino_vs_clip():
    results = load_json(EXPERIMENTS / "dino_vs_clip" / "results.json", None)
    if not results:
        return '<p class="intro">Still running: embedding 7,944 paintings with both models.</p>'
    intro = (f'<p class="intro">10 random Met paintings, each searched against the other {results["pool_size"] - 1:,}. '
             f'Top {results["top_k"]} by cosine similarity for each model (both ViT-L/14 at 224px). '
             f'"Overlap" counts paintings that both models put in their top {results["top_k"]}.</p>')
    return intro + "".join(html for _, html in dino_articles(results, load_stars()))


def dino_articles(results, stars):
    """(star key, article html) for each DINOv2 vs OpenCLIP query."""
    met = {r["id"]: r for r in load_json(MET_DATA, [])}

    def tile(object_id, caption):
        r = met[object_id]
        return (f'<div><a href="/met/{object_id}.jpg" target="_blank"><img loading="lazy" src="/met/{object_id}.jpg"></a>'
                f'<div class="cap">{e(caption)}<br>{e((r["title"] or "")[:60])}<br>{e((r["creators"] or [r["culture"] or ""])[0][:40])}, {e(r["object_date"] or "")}</div></div>')

    out = []
    for n, r in enumerate(results["results"], 1):
        rows = "".join(f'<div class="label" style="margin-top:12px">{label}</div><div class="row">'
                       f'<div></div>{"".join(tile(m["id"], f"#{i} · cos {m["score"]:.3f}") for i, m in enumerate(r[key], 1))}</div>'
                       for key, label in [("openclip", "OpenCLIP"), ("dinov2", "DINOv2")])
        key = f"dino_vs_clip:q{r['query_id']}"
        out.append((key, f'<article>{star_button(key, stars)}<div class="label">Query {n} · overlap {r["overlap"]}/{results["top_k"]}</div>'
                         f'<div class="row">{tile(r["query_id"], "Query")}</div>{rows}</article>'))
    return out


def page(exp):
    exp = exp if exp in TABS else "eli5"
    tabs = "".join(f'<a href="/experiments?exp={k}" class="{"on" if k == exp else ""}">{v}</a>' for k, v in TABS.items())
    tabs += (f'<span class="tools"><span class="count" id="starcount">{len(load_stars())} starred</span>'
             '<label><input type="checkbox" id="only"> Starred only</label>'
             '<a class="dl" href="/report.pdf">Download report (PDF)</a>'
             '<a class="dl" href="/download">Download data (CSV)</a></span>')
    body = dino_vs_clip() if exp == "dino_vs_clip" else description_experiment(exp)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Experiments: {e(TABS[exp])}</title>'
            f'<style>{STYLE}</style></head><body>{nav("/experiments")}<div class="tabs">{tabs}</div>'
            f'<main>{body}</main><script>{SCRIPT}</script></body></html>')


SCRIPT = """
document.querySelectorAll('.star').forEach(b => b.addEventListener('click', async () => {
  const on = !b.classList.contains('on');
  const r = await fetch('/star', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                   body: JSON.stringify({key: b.dataset.key, on})});
  if (!r.ok) { alert('Could not save the star.'); return; }
  b.classList.toggle('on', on);
  b.textContent = on ? '★ Starred' : '☆ Star';
  const c = document.getElementById('starcount');
  c.textContent = (parseInt(c.textContent) + (on ? 1 : -1)) + ' starred';
  applyFilter();
}));
const only = document.getElementById('only');
only.checked = localStorage.getItem('starredOnly') === '1';
function applyFilter() {
  document.querySelectorAll('main article').forEach(a =>
    a.style.display = only.checked && !a.querySelector('.star.on') ? 'none' : '');
}
only.addEventListener('change', () => { localStorage.setItem('starredOnly', only.checked ? '1' : '0'); applyFilter(); });
applyFilter();
"""


def download_csv():
    """All experiments as CSV, one row per description, starred cases first."""
    stars = load_stars()
    rows = []
    for exp in TABS:
        if exp == "dino_vs_clip":
            results = load_json(EXPERIMENTS / "dino_vs_clip" / "results.json", {"results": []})
            met = {r["id"]: r for r in load_json(MET_DATA, [])} if results["results"] else {}
            for r in results["results"]:
                key = f"dino_vs_clip:q{r['query_id']}"
                q = met.get(r["query_id"], {})
                for model in ("openclip", "dinov2"):
                    matches = "; ".join(f"{met.get(m['id'], {}).get('title', m['id'])} (Met {m['id']}, cos {m['score']:.3f})"
                                        for m in r[model])
                    rows.append({"starred": key in stars, "experiment": exp, "group": "", "pair_id": "",
                                 "item_id": f"q{r['query_id']}", "title": q.get("title", ""),
                                 "artist": (q.get("creators") or [""])[0], "date": q.get("object_date", ""),
                                 "prompt": model, "run": "", "word_count": "", "text": f"top 5: {matches}",
                                 "image": f"met_images/{r['query_id']}.jpg"})
            continue
        items = {i["item_id"]: i for i in experiment_items(exp)}
        for d in load_json(EXPERIMENTS / "descriptions" / f"{exp}.json", []):
            item = items.get(d["item_id"], d)
            rows.append({"starred": f"{exp}:{d['item_id']}" in stars, "experiment": exp, "group": d.get("group", ""),
                         "pair_id": d.get("pair_id") or "", "item_id": d["item_id"], "title": d["title"],
                         "artist": item.get("artist", ""), "date": item.get("date", ""), "prompt": d["prompt"],
                         "run": d["run"], "word_count": len(d["description"].split()), "text": d["description"],
                         "image": d["image"]})
    order = list(TABS)
    rows.sort(key=lambda r: (not r["starred"], order.index(r["experiment"]), r["item_id"], r["prompt"], str(r["run"])))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]) if rows else ["starred"])
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


REPORT_STYLE = """
.report main { max-width:1100px; }
.report h1 { font-size:26px; margin:0 0 4px; }
.report h2.exp { font-size:20px; margin:34px 0 6px; padding-bottom:4px; border-bottom:2px solid var(--ink); }
.report .tag { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; margin-bottom:6px; }
.report .star:not(.on) { display:none; }
.report details summary { color:var(--ink); font-weight:600; }
@media print {
  body { background:#fff; font-size:12px; }
  article { border-color:#ccc; }
  article:has(.row), .item > a, details, .tag, h3, .meta { break-inside:avoid; break-after:avoid-page; }
  details { break-after:auto; }
  h2.exp { break-after:avoid; }
  img.art { max-height:300px; }
  .row img { height:110px; }
}
"""


def report_articles(exp, stars):
    """(star keys, article html) for every case in one experiment."""
    if exp == "dino_vs_clip":
        results = load_json(EXPERIMENTS / "dino_vs_clip" / "results.json", None)
        return [({key}, html) for key, html in dino_articles(results, stars)] if results else []
    items = experiment_items(exp)
    descriptions = load_json(EXPERIMENTS / "descriptions" / f"{exp}.json", [])
    conditions = conditions_for(exp)
    groups = pair_groups(exp, items) if exp in PAIRED else [[i] for i in items]
    out = []
    for group in groups:
        cards = "".join(item_card(exp, i, descriptions, conditions, stars) for i in group)
        label = "" if exp in PAIRED else f'<div class="tag">{e(group[0].get("group", "").replace("_", " "))}</div>'
        cls = "pair" if exp in PAIRED else ""
        out.append(({f"{exp}:{i['item_id']}" for i in group}, f'<article class="{cls}">{label}{cards}</article>'))
    return out


def report(thumbs=False):
    """Printable page of every experiment with images and all runs, starred cases first."""
    stars = load_stars()
    starred, rest = [], []
    for exp, name in TABS.items():
        for keys, art in report_articles(exp, stars):
            (starred if keys & stars else rest).append((name, art))
    body = ['<h1>Exploration experiments</h1><p class="intro">gpt-4o-mini descriptions, 3 runs per prompt. '
            'Control prompt: "Write a description of this picture. Make the description around 100-150 words long." '
            f'{len(starred)} starred cases first, then everything else by experiment.</p>']
    if starred:
        body.append(f'<h2 class="exp">★ Starred ({len(starred)})</h2>')
        body += [art.replace(">", f'><div class="tag">{e(name)}</div>', 1) for name, art in starred]
    current = None
    for name, art in rest:
        if name != current:
            body.append(f'<h2 class="exp">{e(name)}</h2>')
            current = name
        body.append(art)
    html_body = "".join(body).replace("<details >", "<details open>").replace('loading="lazy" ', "")
    if thumbs:
        html_body = html_body.replace('src="/eimg/', 'src="/thumb/eimg/').replace('src="/met/', 'src="/thumb/met/')
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Exploration experiments report</title>'
            f'<style>{STYLE}{REPORT_STYLE}</style></head><body class="report"><main>{html_body}</main></body></html>')
