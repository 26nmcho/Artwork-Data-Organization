"""Remove Met objects that aren't paintings (drawings, prints, fans, calligraphy, decorative objects)."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from statistics_report import ERA_ORDER

HARVESTED_FILE = PROJECT / "data" / "met_harvested_data.json"
FILTERED_FILE = PROJECT / "data" / "met_paintings_filtered.json"
REMOVED_FILE = PROJECT / "data" / "met_filtered_out.json"

# Words that mark an object as not a painting.
NOT_PAINTING_NAME = re.compile(
    r"drawing|sketchbook|print|fan\b|fans\b|snuffbox|box|figure|sculpture|statue|souvenir|card|calligraph|"
    r"photograph|furniture|cabinet|chest|vase|bowl|plate|dish|jar|textile|embroider|ornament|frame|mirror|"
    r"clock|book cover|binding")
NOT_PAINTING_CLASS = re.compile(
    r"drawing|print|fans|metalwork|sculpture|lacquer|ceramic|textile|woodwork|stucco|calligraphy|photograph|"
    r"glass|enamel|arms|jewelry|ivories|leather|furniture")
NOT_PAINTING_TECHNIQUE = re.compile(r"^(graphite|pencil|chalk|charcoal)")


def removal_reason(record):
    name = (record["object_name"] or "").lower()
    classification = (record["classification"] or "").lower()
    technique = (record["technique"] or "").lower()
    if NOT_PAINTING_NAME.search(name):
        return f"object_name: {record['object_name']}"
    if NOT_PAINTING_CLASS.search(classification):
        return f"classification: {record['classification']}"
    if NOT_PAINTING_TECHNIQUE.search(technique):
        return f"technique: {record['technique']}"
    return None


def main():
    records = json.loads(HARVESTED_FILE.read_text(encoding="utf-8"))
    kept, removed = [], []
    for record in records:
        reason = removal_reason(record)
        if reason:
            removed.append({"id": record["id"], "title": record["title"], "era": record["era"], "reason": reason})
        else:
            kept.append(record)

    FILTERED_FILE.write_text(json.dumps(kept, indent=1, ensure_ascii=False), encoding="utf-8")
    REMOVED_FILE.write_text(json.dumps(removed, indent=1, ensure_ascii=False), encoding="utf-8")

    before, after = Counter(r["era"] for r in records), Counter(r["era"] for r in kept)
    print(f"kept {len(kept)} of {len(records)}, removed {len(removed)}\n")
    print(f"{'era':22} {'before':>7} {'after':>7}")
    for era in ERA_ORDER:
        print(f"{era:22} {before.get(era, 0):>7} {after.get(era, 0):>7}")
    print("\nmost common removal reasons:")
    for reason, count in Counter(r["reason"] for r in removed).most_common(12):
        print(f"  {reason}: {count}")


if __name__ == "__main__":
    main()
