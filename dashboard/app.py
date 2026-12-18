"""Local dashboard: paintings beside their generated descriptions (python3 dashboard/app.py)."""

import html
import io
import json
import mimetypes
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from PIL import Image

import experiments_page

PROJECT = Path(__file__).resolve().parent.parent
DESCRIPTIONS = PROJECT / "descriptions" / "descriptions.json"
IMAGES_ROOT = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data")
PORT = 8765
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

PROMPT_LABELS = {
    "plain_description": "Plain",
    "less_restriction_alt_text_method": "Alt-text style",
    "high_restrictions_context_for_project": "High restrictions",
}
ERA_ORDER = ["classical", "medieval", "renaissance", "early modernity", "19th century",
             "impressionist period", "post-impressionist", "modern", "contemporary"]


def load_artworks():
    """Group the descriptions by artwork, ordered by era then year."""
    artworks = {}
    for row in json.loads(DESCRIPTIONS.read_text(encoding="utf-8")):
        key = (row["museum"], row["id"])
        art = artworks.setdefault(key, {
            "museum": row["museum"], "id": row["id"], "title": row["title"],
            "year": row["creation date early"], "era": row["era"],
            "abstract": row["abstract"], "descriptions": {},
        })
        art["descriptions"][row["prompt_name"]] = row["generated_description"].strip()
    return sorted(artworks.values(), key=lambda a: (ERA_ORDER.index(a["era"]), a["year"]))


def card(art):
    e = html.escape
    tabs = "".join(
        f'<section><h4>{e(label)}</h4><p>{e(art["descriptions"].get(name, "(none)"))}</p></section>'
        for name, label in PROMPT_LABELS.items()
    )
    year = f"{-art['year']} BCE" if art["year"] < 0 else str(art["year"])
    search = e(f"{art['title']} {art['id']} {year}".lower())
    return f"""
<article data-museum="{art['museum']}" data-era="{e(art['era'])}" data-abstract="{str(art['abstract']).lower()}" data-search="{search}">
  <a class="img" href="/img/{art['museum']}/{art['id']}.jpg" target="_blank"><img loading="lazy" src="/img/{art['museum']}/{art['id']}.jpg" alt=""></a>
  <div class="text">
    <h3>{e(art['title'])}</h3>
    <div class="meta">{art['museum'].title()} #{art['id']} · {year} · {e(art['era'])}{' · abstract' if art['abstract'] else ''}</div>
    <div class="descs">{tabs}</div>
  </div>
</article>"""


def page():
    artworks = load_artworks()
    era_options = "".join(f'<option value="{e}">{e}</option>' for e in ERA_ORDER
                          if any(a["era"] == e for a in artworks))
    cards = "".join(card(a) for a in artworks)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Paintings and descriptions</title>
<style>
  :root {{ --ink:#1d1d1f; --muted:#6e6e73; --line:#e5e5ea; --bg:#fafaf8; --accent:#3a5a8c; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:15px/1.55 -apple-system, "Helvetica Neue", sans-serif; color:var(--ink); background:var(--bg); }}
  nav {{ background:#1d1d1f; padding:10px 28px; display:flex; gap:18px; }}
  nav a {{ color:#d2d2d7; text-decoration:none; font-size:14px; }}
  nav a.on {{ color:#fff; font-weight:600; }}
  header {{ position:sticky; top:0; z-index:1; background:#fff; border-bottom:1px solid var(--line); padding:14px 28px;
           display:flex; gap:12px; align-items:center; flex-wrap:wrap; }}
  header h1 {{ font-size:17px; margin:0 16px 0 0; }}
  select, input {{ font:inherit; padding:6px 10px; border:1px solid var(--line); border-radius:8px; background:#fff; }}
  input {{ width:220px; }}
  #count {{ color:var(--muted); margin-left:auto; }}
  main {{ max-width:1200px; margin:0 auto; padding:20px 28px 60px; }}
  article {{ display:grid; grid-template-columns:340px 1fr; gap:28px; background:#fff; border:1px solid var(--line);
            border-radius:12px; padding:20px; margin-bottom:18px; }}
  .img img {{ width:100%; max-height:420px; object-fit:contain; background:#f2f2ef; border-radius:8px; }}
  h3 {{ margin:0 0 2px; font-size:18px; }}
  .meta {{ color:var(--muted); font-size:13px; margin-bottom:12px; }}
  .descs {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:16px; }}
  section h4 {{ margin:0 0 4px; font-size:12px; text-transform:uppercase; letter-spacing:.04em; color:var(--accent); }}
  section p {{ margin:0; font-size:13.5px; }}
  .single .descs {{ grid-template-columns:1fr; }}
  @media (max-width:1000px) {{ article {{ grid-template-columns:1fr; }} .descs {{ grid-template-columns:1fr; }} }}
</style></head>
<body>
{experiments_page.nav("/")}
<header>
  <h1>Paintings and descriptions</h1>
  <select id="museum"><option value="">All museums</option><option value="chicago">Chicago</option><option value="cleveland">Cleveland</option></select>
  <select id="era"><option value="">All eras</option>{era_options}</select>
  <select id="abstract"><option value="">Abstract and not</option><option value="true">Abstract only</option><option value="false">Not abstract</option></select>
  <select id="prompt"><option value="">All 3 prompts</option>{"".join(f'<option value="{i}">{l}</option>' for i, l in enumerate(PROMPT_LABELS.values()))}</select>
  <input id="q" placeholder="Search title, ID or year">
  <span id="count"></span>
</header>
<main>{cards}</main>
<script>
  const ids = ["museum", "era", "abstract", "prompt", "q"];
  function apply() {{
    const [m, era, ab, pr, q] = ids.map(i => document.getElementById(i).value.toLowerCase());
    let shown = 0;
    document.querySelectorAll("article").forEach(a => {{
      const ok = (!m || a.dataset.museum === m) && (!era || a.dataset.era === era)
        && (!ab || a.dataset.abstract === ab) && (!q || a.dataset.search.includes(q));
      a.style.display = ok ? "" : "none";
      if (ok) shown++;
      a.classList.toggle("single", pr !== "");
      a.querySelectorAll("section").forEach((s, i) => s.style.display = (pr === "" || String(i) === pr) ? "" : "none");
    }});
    document.getElementById("count").textContent = shown + " artworks";
  }}
  ids.forEach(i => document.getElementById(i).addEventListener("input", apply));
  apply();
</script>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        path = unquote(url.path)
        if path == "/":
            self.send(200, page().encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/experiments":
            exp = parse_qs(url.query).get("exp", ["eli5"])[0]
            self.send(200, experiments_page.page(exp).encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/download":
            body = experiments_page.download_csv()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="experiments_starred_first.csv"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/report":
            self.send(200, experiments_page.report().encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/report-print":
            self.send(200, experiments_page.report(thumbs=True).encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/report.pdf":
            self.send_pdf()
        elif path.startswith("/thumb/eimg/"):
            self.send_thumb(experiments_page.IMAGES, path.removeprefix("/thumb/eimg/"))
        elif path.startswith("/thumb/met/"):
            self.send_thumb(IMAGES_ROOT / "met_images", path.removeprefix("/thumb/met/"))
        elif path.startswith("/eimg/"):
            self.send_file(experiments_page.IMAGES, path.removeprefix("/eimg/"))
        elif path.startswith("/met/"):
            self.send_file(IMAGES_ROOT / "met_images", path.removeprefix("/met/"))
        elif path.startswith("/img/"):
            parts = path.split("/")
            if len(parts) == 4 and parts[2] in ("chicago", "cleveland") and parts[3].removesuffix(".jpg").isdigit():
                file = IMAGES_ROOT / f"{parts[2]}_images" / parts[3]
                if file.exists():
                    self.send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "image/jpeg")
                    return
            self.send(404, b"not found", "text/plain")
        else:
            self.send(404, b"not found", "text/plain")

    def do_POST(self):
        if urlparse(self.path).path != "/star":
            self.send(404, b"not found", "text/plain")
            return
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            key, on = data["key"], bool(data["on"])
            assert isinstance(key, str) and key.split(":")[0] in experiments_page.TABS
        except (ValueError, KeyError, AssertionError):
            self.send(400, b"bad request", "text/plain")
            return
        experiments_page.set_star(key, on)
        self.send(200, b"ok", "text/plain")

    def send_file(self, root, relative):
        """Serve a file only if it sits inside root."""
        file = (root / relative).resolve()
        if file.is_relative_to(root.resolve()) and file.is_file():
            self.send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        else:
            self.send(404, b"not found", "text/plain")

    def send_thumb(self, root, relative):
        """Serve a downscaled JPEG so the PDF stays small."""
        file = (root / relative).resolve()
        if not (file.is_relative_to(root.resolve()) and file.is_file()):
            self.send(404, b"not found", "text/plain")
            return
        image = Image.open(file).convert("RGB")
        image.thumbnail((900, 900))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=82)
        self.send(200, buffer.getvalue(), "image/jpeg")

    def send_pdf(self):
        """Print the report page to PDF with headless Chrome."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.pdf"
            subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={tmp}/profile",
                            "--virtual-time-budget=120000", f"--print-to-pdf={out}",
                            f"http://127.0.0.1:{PORT}/report-print"], capture_output=True, timeout=300)
            if not out.exists():
                self.send(500, b"PDF failed; open /report and print it instead", "text/plain")
                return
            body = out.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", 'attachment; filename="experiments_report.pdf"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"open http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
