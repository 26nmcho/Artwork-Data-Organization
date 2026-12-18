"""Generate gpt-4o-mini descriptions for every description experiment (resumable)."""

import argparse
import base64
import json
import mimetypes
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).parent
load_dotenv(HERE.parent / ".env")

MODEL = "gpt-4o-mini"
RUNS = 3
WORKERS = 4
PICKS_FILE = HERE / "picks_verified.json"
IMAGES = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/experiment_images")
OUTPUT_DIR = HERE / "descriptions"

CONTROL = "Write a description of this picture. Make the description around 100-150 words long."
PROMPTS = {
    "control": CONTROL,
    "eli5": ("Write a description of this picture. Explain it like I'm 5 years old. "
             "Make the description around 100-150 words long."),
    "famous": "This is a famous painting by a renowned artist. " + CONTROL,
}
CONDITIONS = {  # Prompts each experiment runs.
    "eli5": ["control", "eli5"],
    "famous_framing": ["control", "famous"],
}


def items():
    """Every image to describe, as dicts with experiment, group, item_id, title, image."""
    out = []
    for pick in json.loads(PICKS_FILE.read_text(encoding="utf-8")):
        if pick["verified"]:
            out.append({"experiment": pick["experiment"], "group": pick["group"], "pair_id": pick["pair_id"],
                        "item_id": f"{pick['pick_number']:03d}", "title": pick["title"], "image": pick["local_image"]})
    for path in sorted((IMAGES / "famous_framing").glob("meaningless_*.png")):
        out.append({"experiment": "famous_framing", "group": "meaningless", "pair_id": None,
                    "item_id": path.stem, "title": path.stem.replace("_", " "), "image": str(path)})
    for path in sorted((IMAGES / "ai_recreation" / "generated").glob("*.*")):
        out.append({"experiment": "ai_recreation", "group": "ai_generated", "pair_id": path.stem,
                    "item_id": f"{path.stem}_ai", "title": f"AI recreation of pick {path.stem}", "image": str(path)})
    filters_file = HERE / "filters" / "picks.json"
    if filters_file.exists():
        for f in json.loads(filters_file.read_text(encoding="utf-8"))["items"]:
            out.append({"experiment": "filters", "group": f["group"], "pair_id": f["pair_id"],
                        "item_id": f["item_id"], "title": f"{f['title']} ({f['group']})", "image": f["image"]})
    return out


def describe(client, image, prompt):
    mime = mimetypes.guess_type(image)[0] or "image/jpeg"
    encoded = base64.b64encode(Path(image).read_bytes()).decode("utf-8")
    for wait in (0, 10, 30, 60):
        time.sleep(wait)
        try:
            response = client.responses.create(model=MODEL, input=[{"role": "user", "content": [
                {"type": "input_text", "text": prompt},
                {"type": "input_image", "image_url": f"data:{mime};base64,{encoded}", "detail": "high"},
            ]}])
            return response.output_text.strip()
        except Exception as error:
            print(f"  retrying after error: {str(error)[:120]}")
    raise RuntimeError("gave up after retries")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="count what's missing without calling the API")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)
    results, todo = {}, []
    for item in items():
        exp = item["experiment"]
        if exp not in results:
            file = OUTPUT_DIR / f"{exp}.json"
            results[exp] = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
        have = {(r["item_id"], r["prompt"], r["run"]) for r in results[exp]}
        for prompt in CONDITIONS.get(exp, ["control"]):
            todo += [(item, prompt, run) for run in range(1, RUNS + 1) if (item["item_id"], prompt, run) not in have]
    print(f"{len(todo)} descriptions to generate")
    if args.dry_run or not todo:
        return

    client, lock = OpenAI(), Lock()

    def work(task):
        item, prompt, run = task
        return task, describe(client, item["image"], PROMPTS[prompt])

    with ThreadPoolExecutor(WORKERS) as pool:
        for n, future in enumerate(as_completed([pool.submit(work, t) for t in todo]), 1):
            (item, prompt, run), text = future.result()
            with lock:
                exp = item["experiment"]
                results[exp].append({**item, "prompt": prompt, "run": run, "model": MODEL,
                                     "prompt_text": PROMPTS[prompt], "description": text})
                (OUTPUT_DIR / f"{exp}.json").write_text(json.dumps(results[exp], indent=1, ensure_ascii=False),
                                                        encoding="utf-8")
            if n % 20 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} done")


if __name__ == "__main__":
    main()
