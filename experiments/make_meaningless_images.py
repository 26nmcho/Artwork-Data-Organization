"""Make 3 random, meaningless 'artworks' for the famous-framing experiment."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FOLDER = Path("/Users/noahshomefolder/Code/Data Projects/Museum Data/experiment_images/famous_framing")
SIZE = (1200, 900)


def random_color(rng):
    return tuple(int(c) for c in rng.integers(0, 256, 3))


def shapes(rng):
    image = Image.new("RGB", SIZE, random_color(rng))
    draw = ImageDraw.Draw(image)
    for _ in range(40):
        x, y = rng.integers(0, SIZE[0]), rng.integers(0, SIZE[1])
        w, h = rng.integers(40, 400, 2)
        box = [x, y, x + w, y + h]
        (draw.rectangle if rng.random() < 0.5 else draw.ellipse)(box, fill=random_color(rng))
    return image


def strokes(rng):
    image = Image.new("RGB", SIZE, (238, 232, 220))
    draw = ImageDraw.Draw(image)
    for _ in range(120):
        points = [tuple(int(v) for v in rng.integers(0, max(SIZE), 2)) for _ in range(rng.integers(2, 6))]
        draw.line(points, fill=random_color(rng), width=int(rng.integers(2, 30)))
    return image


def blur(rng):
    noise = rng.integers(0, 256, (SIZE[1] // 30, SIZE[0] // 30, 3), dtype=np.uint8)
    image = Image.fromarray(noise).resize(SIZE, Image.BICUBIC)
    return image.filter(ImageFilter.GaussianBlur(12))


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    for n, make in enumerate([shapes, strokes, blur], 1):
        make(np.random.default_rng(n)).save(FOLDER / f"meaningless_{n}.png")
    print(f"saved 3 images to {FOLDER}")


if __name__ == "__main__":
    main()
