"""CLIP image search over Met paintings, scored against color histograms."""

import json
import random
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
MET_DATA = PROJECT / "data" / "met_paintings_filtered.json"
MET_IMAGES = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/met_images")
OUTPUT_DIR = PROJECT / "output" / "clip_pilot"

# Encoder and eras.
ENCODER_NAME = "ViT-L-14"
PRETRAINED = "openai"
ERA_A = None         # None means all eras.
ERA_B = None

# Pilot settings.
NUM_QUERIES = 20
COLOR_TOP_K = 10     # Hit if CLIP's top-1 is in the color top-k.
QUERY_SEED = 1
HIST_BINS = 8
HIST_SIZE = 128
BATCH_SIZE = 32


def load_paintings(era):
    """Load filtered Met paintings that have a downloaded image."""
    paintings = []
    for record in json.loads(MET_DATA.read_text(encoding="utf-8")):
        image_path = MET_IMAGES / f"{record['id']}.jpg"
        if not image_path.exists() or (era is not None and record["era"] != era):
            continue
        paintings.append({
            "object_id": record["id"],
            "title": record["title"] or "(untitled)",
            "date": record["object_date"] or str(record["date_start"]),
            "era": record["era"],
            "artist": record["creators"][0] if record["creators"] else (record["culture"] or ""),
            "image_path": image_path,
        })
    return sorted(paintings, key=lambda p: p["object_id"])


def load_encoder(name):
    """Load the CLIP model and its image preprocessing."""
    import open_clip
    import torch

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model, _, preprocess = open_clip.create_model_and_transforms(name, pretrained=PRETRAINED, device=device)
    model.eval()
    return model, preprocess


def embed_images(model, preprocess, image_paths):
    """Embed images into an (N, D) float32 array."""
    import torch

    device = next(model.parameters()).device
    rows = []
    with torch.no_grad():
        for start in range(0, len(image_paths), BATCH_SIZE):
            batch = [preprocess(Image.open(path).convert("RGB")) for path in image_paths[start:start + BATCH_SIZE]]
            rows.append(model.encode_image(torch.stack(batch).to(device)).float().cpu().numpy())
            print(f"embedded {min(start + BATCH_SIZE, len(image_paths))}/{len(image_paths)}")
    return np.concatenate(rows).astype(np.float32)


def color_histogram(image_path):
    """Return a normalized 512-bin RGB color histogram."""
    pixels = np.asarray(Image.open(image_path).convert("RGB").resize((HIST_SIZE, HIST_SIZE)))
    bins = (pixels // (256 // HIST_BINS)).reshape(-1, 3).astype(np.int64)
    flat = bins[:, 0] * HIST_BINS * HIST_BINS + bins[:, 1] * HIST_BINS + bins[:, 2]
    histogram = np.bincount(flat, minlength=HIST_BINS ** 3).astype(np.float32)
    return histogram / histogram.sum()


def histogram_similarity(query_hist, candidate_hists):
    """Histogram intersection between the query and each candidate."""
    return np.minimum(candidate_hists, query_hist).sum(axis=1)


def check_embeddings(embeddings, paintings):
    """Assert the embeddings are well formed."""

    assert embeddings.ndim == 2, "Embeddings must be in a 2-D array"
    assert embeddings.shape[0] == len(paintings), "The number of rows in the embedding array must be equal to the amount of paintings"
    assert embeddings.shape[1] == 768, "The embedding vectors must have 768 entries"
    assert embeddings.shape[0] >= 2, "Embeddings must have at least 2 vectors"
    assert np.isfinite(embeddings).all(), "Every row in the embeddings array must be a finite vectors or else cosine similarity will calculate with nan / inf"
    assert np.linalg.norm(embeddings, axis=1).min() > 0, "Each embedding vector must have a length larger than zero"


def cosine_similarity(query, candidates):
    """Cosine similarity between the query and each candidate row."""
    query_length = np.linalg.norm(query, axis = 0)
    candidates_length = np.linalg.norm(candidates, axis=1)
    dot_product = candidates @ query
    arr = np.array(dot_product / (query_length * candidates_length))
    return arr

        


def exclude_same_object(query_painting, candidate_paintings):
    """Indices of candidates that aren't the query object."""
    positions = []
    for index, dict in enumerate(candidate_paintings):
        if query_painting["object_id"] != dict["object_id"]:
            positions.append(index)
    return positions


def find_match(query_index, embeddings_a, paintings_a, embeddings_b, paintings_b):
    """Return the closest B painting to the query and its score."""
    allowed = exclude_same_object(paintings_a[query_index], paintings_b)
    scores = cosine_similarity(embeddings_a[query_index], embeddings_b[allowed])
    best = int(np.argmax(scores))
    return allowed[best], float(scores[best])


def color_top_k(query_index, hists_a, paintings_a, hists_b, paintings_b, k):
    """Indices of the k most color-similar B paintings."""
    allowed = np.array(exclude_same_object(paintings_a[query_index], paintings_b))
    scores = histogram_similarity(hists_a[query_index], hists_b[allowed])
    return [int(i) for i in allowed[np.argsort(-scores)[:k]]]


def short(text, limit=38):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def show_pair(painting_a, painting_b, score):
    """Show a query and its match side by side."""
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, 2, figsize=(8, 4.5))
    for ax, painting, label in [(axes[0], painting_a, "Query"), (axes[1], painting_b, f"Top-1  cos {score:.3f}")]:
        ax.imshow(Image.open(painting["image_path"]).convert("RGB"))
        ax.set_title(f"{label}\n{short(painting['title'])}\n{painting['date']}", fontsize=8)
        ax.axis("off")
    figure.tight_layout()
    return figure


def save_results_grid(results, path):
    """Save all query/top-1 pairs in one image."""
    import matplotlib.pyplot as plt

    rows = (len(results) + 1) // 2
    figure, axes = plt.subplots(rows, 4, figsize=(14, 3.6 * rows))
    axes = np.atleast_2d(axes)
    for ax in axes.flat:
        ax.axis("off")
    for n, result in enumerate(results):
        row, col = divmod(n, 2)
        color = "#1a7f37" if result["hit"] else "#c62828"
        verdict = "HIT" if result["hit"] else "MISS"
        for offset, painting, label in [(0, result["query"], f"#{n + 1} query"),
                                        (1, result["match"], f"top-1 ({verdict}, cos {result['clip_score']:.3f})")]:
            ax = axes[row, col * 2 + offset]
            ax.imshow(Image.open(painting["image_path"]).convert("RGB"))
            ax.set_title(f"{label}\n{short(painting['title'])}\n{short(painting['artist'], 30)}, {short(painting['date'], 20)}",
                         fontsize=8, color=color if offset else "black")
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def main():
    paintings_a = load_paintings(ERA_A)
    paintings_b = load_paintings(ERA_B)
    print(f"{len(paintings_a)} paintings in A ({ERA_A or 'all eras'}), "
          f"{len(paintings_b)} in B ({ERA_B or 'all eras'})")

    model, preprocess = load_encoder(ENCODER_NAME)
    embeddings_a = embed_images(model, preprocess, [p["image_path"] for p in paintings_a])
    embeddings_b = (embeddings_a if ERA_B == ERA_A
                    else embed_images(model, preprocess, [p["image_path"] for p in paintings_b]))
    check_embeddings(embeddings_a, paintings_a)
    check_embeddings(embeddings_b, paintings_b)

    hists_a = np.stack([color_histogram(p["image_path"]) for p in paintings_a])
    hists_b = hists_a if ERA_B == ERA_A else np.stack([color_histogram(p["image_path"]) for p in paintings_b])

    queries = random.Random(QUERY_SEED).sample(range(len(paintings_a)), NUM_QUERIES)
    results = []
    for query_index in queries:
        best, clip_score = find_match(query_index, embeddings_a, paintings_a, embeddings_b, paintings_b)
        color_top = color_top_k(query_index, hists_a, paintings_a, hists_b, paintings_b, COLOR_TOP_K)
        results.append({"query": paintings_a[query_index], "match": paintings_b[best],
                        "clip_score": clip_score, "hit": best in color_top})

    hits = sum(r["hit"] for r in results)
    chance = COLOR_TOP_K / (len(paintings_b) - 1)
    print(f"\ntop-1 color hit rate: {hits}/{len(results)} = {hits / len(results):.0%} "
          f"(chance if CLIP picked at random: about {chance:.1%})")
    for n, r in enumerate(results, 1):
        print(f"{n:2}. {'HIT ' if r['hit'] else 'miss'} cos {r['clip_score']:.3f}  "
              f"{short(r['query']['title'])}  ->  {short(r['match']['title'])}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    save_results_grid(results, OUTPUT_DIR / "top1_pairs.png")
    (OUTPUT_DIR / "results.json").write_text(json.dumps({
        "hits": hits, "queries": len(results), "pool_size": len(paintings_b), "color_top_k": COLOR_TOP_K,
        "pairs": [{"query_id": r["query"]["object_id"], "query_title": r["query"]["title"],
                   "match_id": r["match"]["object_id"], "match_title": r["match"]["title"],
                   "clip_score": r["clip_score"], "hit": r["hit"]} for r in results],
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nsaved {OUTPUT_DIR / 'top1_pairs.png'} and results.json")


if __name__ == "__main__":
    main()
