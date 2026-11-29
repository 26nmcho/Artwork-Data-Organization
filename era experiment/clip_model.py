"""Subject-based image-to-image search with a CLIP-family encoder (v1 shell).

Planned flow (next session):
    preprocessed era-A and era-B paintings -> encoder -> embeddings
    -> random era-A query -> cosine similarity against era B
       (excluding the same object ID) -> top match shown side by side

Status: shell only, nothing runs yet. Once it does, its output is a DEMO,
not evidence: it "runs", it doesn't "work", until there's a real evaluation.
"""

import numpy as np

# Open decisions (Noah's to make)
ENCODER_NAME = "ViT-L-14"  # OpenCLIP ViT-L/14 (Noah's choice, 2026-11-28)
PRETRAINED = "openai"      # original CLIP weights (Noah's choice, 2026-11-28)
ERA_A = None         # TODO(Noah): what "classical period" means
ERA_B = None         # TODO(Noah): the second era


def load_paintings(era):
    """Load the preprocessed paintings for one era (comes from the preprocessing step).

    Input:  era (str), the era label from your date -> era rule.
    Output: list of N dicts with keys object_id, title, date, image_path.
    """
    raise NotImplementedError


def load_encoder(name):
    """Load the chosen encoder. Claude fills this in once you pick one.

    Input:  name (str), the encoder name.
    Output: (model, preprocess): the model, plus the function that turns an image
            into the tensor the model expects.
    """
    raise NotImplementedError


def embed_images(model, preprocess, image_paths):
    """Turn images into embedding vectors. Claude fills this in.

    Input:  N image paths.
    Output: float32 array of shape (N, D), one row per image, same order as the input.
    """
    raise NotImplementedError


def check_embeddings(embeddings, paintings):
    """YOUR TODO (Noah): sanity checks with asserts.

    Input:  embeddings, array of shape (N, D); paintings, list of N dicts.
    Output: None. Raise AssertionError if something is off
            (e.g. row count != len(paintings), wrong number of dimensions, NaNs).
    """
    raise NotImplementedError


def cosine_similarity(query, candidates):
    """YOUR TODO (Noah): write in NumPy.

    Input:  query, array of shape (D,); candidates, array of shape (M, D).
    Output: array of shape (M,): cosine similarity between query and each
            candidate row, each value in [-1, 1].
    """
    raise NotImplementedError


def exclude_same_object(query_painting, candidate_paintings):
    """YOUR TODO (Noah): the filter.

    Input:  query_painting (dict); candidate_paintings, list of M dicts.
    Output: indices (list of int) of the candidates whose object_id is
            different from the query's.
    """
    raise NotImplementedError


def find_match(query_index, embeddings_a, paintings_a, embeddings_b, paintings_b):
    """Find the era-B painting closest to one era-A painting.
    Uses your cosine_similarity and exclude_same_object.

    Output: (best_index_in_b, score).
    """
    raise NotImplementedError


def show_pair(painting_a, painting_b, score):
    """Show both images side by side with titles, dates and the score. Claude fills this in."""
    raise NotImplementedError


def main():
    # 1. load era-A and era-B paintings      4. pick a random era-A query
    # 2. load the encoder, embed both eras    5. find_match -> show_pair
    # 3. check_embeddings on both
    raise NotImplementedError


if __name__ == "__main__":
    main()
