"""Collect Met painting metadata (no descriptions) into data/met_harvested_data.json."""

import json
import sys
import time
from collections import Counter
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from statistics_report import ERA_ORDER, return_era

API = "https://collectionapi.metmuseum.org/public/collection"
SEARCH_URL = f"{API}/v1.1/search"
OBJECT_URL = f"{API}/v1/objects"
PAGE_SIZE = 500
SEARCH_RESULT_CAP = 10000  # Search stops returning IDs past this.
DELAY = 0.1
SAVE_EVERY = 50
BLOCKED_WAITS = [30, 60, 120, 240]  # Waits after a 403/429.
ERROR_WAITS = [1, 2, 4, 8]
RETRY_PASSES = 3
PASS_COOLDOWN = 300

OUTPUT_FILE = PROJECT / "data" / "met_harvested_data.json"
SKIPPED_FILE = PROJECT / "data" / "met_skipped_artworks.json"
PROGRESS_FILE = PROJECT / "data" / "met_progress.json"

session = requests.Session()
session.headers["User-Agent"] = "artwork-data-organization/1.0 (research script)"


class FetchFailed(Exception):
    pass


def get_json(url, params=None):
    """Return JSON, None on 404, or raise FetchFailed after retries."""
    attempt = 0
    while True:
        try:
            response = session.get(url, params=params, timeout=30)
            if response.status_code == 404:
                return None
            if response.status_code in (403, 429):
                waits, error = BLOCKED_WAITS, f"status {response.status_code}, throttled"
            elif response.status_code >= 500:
                waits, error = ERROR_WAITS, f"status {response.status_code}"
            else:
                response.raise_for_status()
                return response.json()
        except (requests.RequestException, ValueError) as exception:
            waits, error = ERROR_WAITS, str(exception)
        if attempt >= len(waits):
            raise FetchFailed(f"{url}: {error}")
        print(f"  retry {attempt + 1}/{len(waits)} for {url} ({error}), waiting {waits[attempt]}s")
        time.sleep(waits[attempt])
        attempt += 1


def search_department(department_id, name):
    params = {"q": "*", "medium": "Paintings", "hasImages": "true", "departmentId": department_id,
              "limit": PAGE_SIZE, "offset": 0}
    ids = []
    while True:
        page = get_json(SEARCH_URL, params)
        batch = page.get("objectIDs") or []
        ids.extend(batch)
        total = page.get("total", 0)
        params["offset"] += PAGE_SIZE
        if not batch or params["offset"] >= total:
            break
        time.sleep(DELAY)
    if total > SEARCH_RESULT_CAP:
        print(f"  WARNING: {name} has {total} results, search only returns the first {SEARCH_RESULT_CAP}")
    if total:
        print(f"search: {name}: {len(ids)}/{total} ids")
    return ids


def collect_object_ids():
    # One search per department to get past the 10,000 cap.
    departments = get_json(f"{API}/v1/departments")["departments"]
    ids = []
    for department in departments:
        ids.extend(search_department(department["departmentId"], department["displayName"]))
        time.sleep(DELAY)
    ids = list(dict.fromkeys(ids))
    print(f"search: {len(ids)} unique ids")
    return ids


def build_record(obj):
    creators = [
        f"{c['name']} ({c['role']})" if c.get("role") else c["name"]
        for c in (obj.get("constituents") or [])
        if c.get("name")
    ]
    if not creators and obj.get("artistDisplayName"):
        creators = [obj["artistDisplayName"]]
    date_start = obj.get("objectBeginDate")
    return {
        "id": obj["objectID"],
        "title": obj.get("title") or None,
        "date_start": date_start,
        "date_end": obj.get("objectEndDate"),
        "object_date": obj.get("objectDate") or None,
        "era": return_era(date_start) if date_start is not None else None,
        "creators": creators,
        "artist_bio": obj.get("artistDisplayBio") or None,
        "technique": obj.get("medium") or None,
        "culture": obj.get("culture") or None,
        "place_of_origin": obj.get("country") or None,
        "department": obj.get("department") or None,
        "classification": obj.get("classification") or None,
        "object_name": obj.get("objectName") or None,
        "is_public_domain": obj.get("isPublicDomain"),
        "image": obj.get("primaryImage"),
        "image_small": obj.get("primaryImageSmall") or None,
        "object_url": obj.get("objectURL") or None,
        "api_link": f"{OBJECT_URL}/{obj['objectID']}",
    }


def save(progress):
    # Write then swap so a stop can't corrupt progress.
    temp = PROGRESS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(progress), encoding="utf-8")
    temp.replace(PROGRESS_FILE)


def fetch_pass(progress, todo):
    """Fetch each ID and return the ones that still failed."""
    failed = []
    for count, object_id in enumerate(todo, 1):
        try:
            obj = get_json(f"{OBJECT_URL}/{object_id}")
        except FetchFailed as error:
            print(f"  failed, will retry later: {error}")
            failed.append(object_id)
            continue
        if obj is None:
            progress["skipped"].append({"id": object_id, "reason": "object not found (404)"})
        elif not obj.get("primaryImage"):
            progress["skipped"].append({"id": object_id, "title": obj.get("title"),
                                        "reason": "empty primaryImage",
                                        "is_public_domain": obj.get("isPublicDomain")})
        else:
            progress["kept"].append(build_record(obj))
        progress["done"].append(object_id)

        if count % SAVE_EVERY == 0:
            save(progress)
            print(f"objects: {len(progress['done'])}/{len(progress['ids'])} "
                  f"(kept {len(progress['kept'])}, skipped {len(progress['skipped'])}, "
                  f"failed this pass {len(failed)})")
        time.sleep(DELAY)
    save(progress)
    return failed


def main():
    if PROGRESS_FILE.exists():
        progress = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        if not progress.get("ids_by_department"):
            # Add IDs the old capped search missed.
            known = set(progress["ids"])
            missing = [i for i in collect_object_ids() if i not in known]
            progress["ids"].extend(missing)
            progress["ids_by_department"] = True
            save(progress)
            print(f"added {len(missing)} ids the single search missed")
        print(f"resuming: {len(progress['done'])}/{len(progress['ids'])} objects already fetched")
    else:
        progress = {"ids": collect_object_ids(), "ids_by_department": True,
                    "done": [], "kept": [], "skipped": []}
        save(progress)

    done = set(progress["done"])
    failed = fetch_pass(progress, [i for i in progress["ids"] if i not in done])
    for retry_pass in range(1, RETRY_PASSES + 1):
        if not failed:
            break
        print(f"\nretry pass {retry_pass}/{RETRY_PASSES}: {len(failed)} objects, "
              f"waiting {PASS_COOLDOWN}s first")
        time.sleep(PASS_COOLDOWN)
        failed = fetch_pass(progress, failed)

    OUTPUT_FILE.write_text(json.dumps(progress["kept"], indent=1, ensure_ascii=False), encoding="utf-8")
    SKIPPED_FILE.write_text(json.dumps(progress["skipped"], indent=1, ensure_ascii=False), encoding="utf-8")

    kept = progress["kept"]
    eras = Counter(r["era"] for r in kept)
    print(f"\nkept {len(kept)}, skipped {len(progress['skipped'])}")
    print(f"public domain: {sum(1 for r in kept if r['is_public_domain'])}, "
          f"not public domain: {sum(1 for r in kept if not r['is_public_domain'])}")
    for era in ERA_ORDER:
        print(f"  {era:22} {eras.get(era, 0)}")
    if eras.get(None):
        print(f"  {'no date':22} {eras[None]}")
    print(f"wrote {OUTPUT_FILE.relative_to(PROJECT)} and {SKIPPED_FILE.relative_to(PROJECT)}")
    if failed:
        print(f"\n{len(failed)} objects still failed after {RETRY_PASSES} retry passes: "
              f"run the script again to retry just those. IDs: {failed}")


if __name__ == "__main__":
    main()
