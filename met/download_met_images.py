"""Download Met images to Museum Data/met_images (--limit N for a fixed sample)."""

import argparse
import json
import random
import time
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT / "data" / "met_paintings_filtered.json"
FOLDER = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/met_images")
FAILED_FILE = FOLDER / "failed_downloads.json"
SEED = 0
DELAY = 0.1
WAITS = [5, 15, 30, 60]  # Retry waits in seconds.

session = requests.Session()
session.headers["User-Agent"] = "artwork-data-organization/1.0 (research script)"


def download(url, path):
    for attempt in range(len(WAITS) + 1):
        try:
            response = session.get(url, timeout=60)
            if response.status_code == 200 and response.content:
                path.write_bytes(response.content)
                return True
            error = f"status {response.status_code}"
            if response.status_code == 404:
                return False
        except requests.RequestException as exception:
            error = str(exception)
        if attempt < len(WAITS):
            print(f"  retry {attempt + 1}/{len(WAITS)} for {url} ({error}), waiting {WAITS[attempt]}s")
            time.sleep(WAITS[attempt])
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="download a fixed random sample of this many paintings")
    args = parser.parse_args()

    paintings = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    if args.limit:
        paintings = random.Random(SEED).sample(paintings, args.limit)
    FOLDER.mkdir(parents=True, exist_ok=True)

    failed = []
    for count, painting in enumerate(paintings, 1):
        path = FOLDER / f"{painting['id']}.jpg"
        if path.exists():
            continue
        if not download(painting["image_small"] or painting["image"], path):
            failed.append(painting["id"])
        if count % 100 == 0:
            print(f"images: {count}/{len(paintings)} (failed {len(failed)})")
        time.sleep(DELAY)

    FAILED_FILE.write_text(json.dumps(failed), encoding="utf-8")
    have = sum((FOLDER / f"{p['id']}.jpg").exists() for p in paintings)
    print(f"done: {have}/{len(paintings)} images in {FOLDER}, {len(failed)} failed")


if __name__ == "__main__":
    main()
