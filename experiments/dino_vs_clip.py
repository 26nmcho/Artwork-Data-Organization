"""Compare DINOv2 and OpenCLIP top-5 matches for 10 random Met paintings."""

import json
import random
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "era experiment"))
import clip_model as cm

CACHE = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/embeddings")
OUTPUT_FILE = HERE / "dino_vs_clip" / "results.json"
DINO_NAME = "vit_large_patch14_dinov2.lvd142m"
NUM_QUERIES = 10
TOP_K = 5
SEED = 7


def embed_dino(paths):
    import timm

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = timm.create_model(DINO_NAME, pretrained=True, num_classes=0, img_size=224).to(device).eval()
    config = {**timm.data.resolve_data_config({}, model=model), "input_size": (3, 224, 224)}
    transform = timm.data.create_transform(**config)
    rows = []
    with torch.no_grad():
        for start in range(0, len(paths), cm.BATCH_SIZE):
            batch = torch.stack([transform(Image.open(p).convert("RGB")) for p in paths[start:start + cm.BATCH_SIZE]])
            rows.append(model(batch.to(device)).float().cpu().numpy())
            print(f"dino embedded {min(start + cm.BATCH_SIZE, len(paths))}/{len(paths)}")
    return np.concatenate(rows).astype(np.float32)


def cached(name, ids, compute):
    """Load embeddings from the cache if they match these IDs, else compute and save them."""
    file = CACHE / f"{name}.npz"
    if file.exists():
        saved = np.load(file)
        if saved["ids"].tolist() == ids:
            return saved["embeddings"]
    embeddings = compute()
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(file, ids=np.array(ids), embeddings=embeddings)
    return embeddings


def top_k(query_index, embeddings, paintings):
    allowed = cm.exclude_same_object(paintings[query_index], paintings)
    scores = cm.cosine_similarity(embeddings[query_index], embeddings[allowed])
    order = np.argsort(-scores)[:TOP_K]
    return [{"id": paintings[allowed[i]]["object_id"], "score": float(scores[i])} for i in order]


def main():
    paintings = cm.load_paintings(None)
    ids = [p["object_id"] for p in paintings]
    paths = [p["image_path"] for p in paintings]

    def clip():
        model, preprocess = cm.load_encoder(cm.ENCODER_NAME)
        return cm.embed_images(model, preprocess, paths)

    clip_emb = cached("met_openclip_vitl14", ids, clip)
    dino_emb = cached("met_dinov2_vitl14_224", ids, lambda: embed_dino(paths))
    cm.check_embeddings(clip_emb, paintings)
    assert dino_emb.shape == (len(paintings), 1024), "DINOv2 ViT-L embeddings should have 1024 entries"

    queries = random.Random(SEED).sample(range(len(paintings)), NUM_QUERIES)
    results = []
    for q in queries:
        clip_top, dino_top = top_k(q, clip_emb, paintings), top_k(q, dino_emb, paintings)
        overlap = len({m["id"] for m in clip_top} & {m["id"] for m in dino_top})
        results.append({"query_id": paintings[q]["object_id"], "openclip": clip_top, "dinov2": dino_top,
                        "overlap": overlap})
        print(f"{paintings[q]['title'][:40]:40} top-{TOP_K} overlap {overlap}/{TOP_K}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps({"pool_size": len(paintings), "top_k": TOP_K, "seed": SEED,
                                       "dino_model": DINO_NAME, "results": results}, indent=1), encoding="utf-8")
    print(f"saved {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
