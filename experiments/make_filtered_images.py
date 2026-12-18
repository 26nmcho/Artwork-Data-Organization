"""Apply color and Instagram-style filters to random Met paintings for the filter experiment."""

import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

HERE = Path(__file__).parent
MET_DATA = HERE.parent / "data" / "met_paintings_filtered.json"
MET_IMAGES = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/met_images")
OUT_IMAGES = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/experiment_images/filters")
PICKS_FILE = HERE / "filters" / "picks.json"
SEED = 11
N_PAINTINGS = 6
MAX_SIDE = 1600
MIN_SATURATION = 20


def grayscale(img):
    return ImageOps.grayscale(img).convert("RGB")


def sepia(img):
    matrix = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]])
    arr = np.asarray(img, dtype=np.float32) @ matrix.T
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def invert(img):
    return ImageOps.invert(img)


def hue_shift(img):
    h, s, v = img.convert("HSV").split()
    h = h.point(lambda x: (x + 128) % 256)
    return Image.merge("HSV", (h, s, v)).convert("RGB")


def instagram(img):
    img = ImageEnhance.Contrast(img).enhance(1.35)
    img = ImageEnhance.Color(img).enhance(1.5)
    arr = np.asarray(img, dtype=np.float32)
    arr *= np.array([1.08, 1.0, 0.88])
    h, w = arr.shape[:2]
    y, x = np.ogrid[-1:1:complex(0, h), -1:1:complex(0, w)]
    arr *= (1 - 0.45 * np.clip(np.sqrt(x ** 2 + y ** 2) - 0.5, 0, 1))[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


FILTERS = {"original": lambda img: img, "grayscale": grayscale}


def main():
    paintings = [r for r in json.loads(MET_DATA.read_text(encoding="utf-8"))
                 if (MET_IMAGES / f"{r['id']}.jpg").exists()]
    order = random.Random(SEED).sample(paintings, len(paintings))
    OUT_IMAGES.mkdir(parents=True, exist_ok=True)
    items, skipped, kept = [], [], 0
    for r in order:
        if kept == N_PAINTINGS:
            break
        img = Image.open(MET_IMAGES / f"{r['id']}.jpg").convert("RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        if np.asarray(img.convert("HSV"))[..., 1].mean() < MIN_SATURATION:
            skipped.append(r["id"])
            print(f"{r['id']}: skipped, no color")
            continue
        kept += 1
        for name, apply in FILTERS.items():
            path = OUT_IMAGES / f"{r['id']}_{name}.jpg"
            apply(img).save(path, "JPEG", quality=92)
            items.append({"item_id": f"{r['id']}_{name}", "pair_id": r["id"], "group": name, "title": r["title"],
                          "artist": (r["creators"] or [r["culture"] or ""])[0], "date": r["object_date"],
                          "source": "met", "image": str(path)})
        print(f"{r['id']}: {r['title'][:60]}")
    PICKS_FILE.parent.mkdir(exist_ok=True)
    PICKS_FILE.write_text(json.dumps({"seed": SEED, "pool_size": len(paintings), "min_saturation": MIN_SATURATION,
                                      "skipped_no_color": skipped, "filters": list(FILTERS),
                                      "items": items}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"seed {SEED}: {len(items)} images saved")


if __name__ == "__main__":
    main()
