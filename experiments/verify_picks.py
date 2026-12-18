"""Check each chatbot pick against its source, download its image, and write picks_verified.json."""

import json
import re
import time
import unicodedata
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

HERE = Path(__file__).parent
PICKS_FILE = HERE / "picks.json"
VERIFIED_FILE = HERE / "picks_verified.json"
IMAGES_ROOT = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/experiment_images")
MAX_SIDE = 1600

session = requests.Session()
session.headers["User-Agent"] = "artwork-data-organization/1.0 (research script)"


def normalize(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", text).split()


def titles_match(a, b):
    """True if most words of the shorter title appear in the other."""
    wa, wb = set(normalize(a)), set(normalize(b))
    short, long = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    return bool(short) and len(short & long) / len(short) >= 0.6


def get(url, **kwargs):
    for wait in (0, 5, 15, 30):
        time.sleep(wait)
        try:
            response = session.get(url, timeout=60, **kwargs)
            if response.status_code == 200:
                return response
            if response.status_code == 404:
                return None
        except requests.RequestException:
            pass
    return None


def check_met(pick):
    obj = get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{pick['object_id']}")
    if obj is None:
        return None, "Met object not found"
    obj = obj.json()
    problems = []
    if not titles_match(pick["title"], obj.get("title")):
        problems.append(f"title mismatch: Met says {obj.get('title')!r}")
    if not obj.get("isPublicDomain"):
        problems.append("not public domain")
    url = obj.get("primaryImageSmall") or obj.get("primaryImage")
    if not url:
        problems.append("no image")
    return url, "; ".join(problems)


def check_wikimedia(pick):
    response = get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "titles": f"File:{pick['object_id']}",
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": MAX_SIDE})
    if response is None:
        return None, "Commons API failed"
    page = next(iter(response.json()["query"]["pages"].values()))
    if "imageinfo" not in page:
        return None, "Commons file not found"
    info = page["imageinfo"][0]
    license_name = info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
    problems = []
    if not re.search(r"public domain|pd|cc0|cc by", license_name, re.I):
        problems.append(f"license unclear: {license_name!r}")
    return info.get("thumburl") or info["url"], "; ".join(problems)


def check_nga(pick):
    return pick["image_url"], ""


def main():
    picks = json.loads(PICKS_FILE.read_text(encoding="utf-8"))
    checkers = {"met": check_met, "wikimedia": check_wikimedia, "nga": check_nga}
    verified = []
    for n, pick in enumerate(picks, 1):
        url, problem = checkers[pick["source"]](pick)
        path = IMAGES_ROOT / pick["experiment"] / f"{n:03d}.jpg"
        if url:
            response = get(url)
            if response is None:
                problem = "; ".join(filter(None, [problem, "image download failed"]))
            else:
                image = Image.open(BytesIO(response.content)).convert("RGB")
                image.thumbnail((MAX_SIDE, MAX_SIDE))
                path.parent.mkdir(parents=True, exist_ok=True)
                image.save(path, quality=92)
        ok = path.exists() and not problem
        verified.append({**pick, "pick_number": n, "verified": ok, "problem": problem,
                         "local_image": str(path) if path.exists() else None})
        print(f"{n:3} {'ok ' if ok else 'BAD'} {pick['experiment']:15} {pick['title'][:45]:45} {problem}")
        time.sleep(0.3)
    VERIFIED_FILE.write_text(json.dumps(verified, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{sum(v['verified'] for v in verified)}/{len(verified)} verified")


if __name__ == "__main__":
    main()
