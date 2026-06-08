#! /bin/env python3

import argparse
import numpy as np
from pathlib import Path
from PIL import Image


def crop_to_content(img: Path, tolerance: int = 0):
    im = Image.open(img).convert("RGB")
    data = np.array(im)

    bg_color = data[0, 0]

    non_bg_mask = np.any(np.abs(data.astype(int) - bg_color) > tolerance, axis=2)

    rows = np.any(non_bg_mask, axis=1)
    cols = np.any(non_bg_mask, axis=0)

    row_min, row_max = np.where(rows)[0][[0, -1]]
    col_min, col_max = np.where(cols)[0][[0, -1]]

    x = 1 if tolerance > 0 else 0
    im = im.crop((max(0, col_min - x), max(0, row_min - x),
                  min(im.size[0], col_max + x + 1), min(im.size[1], row_max + x + 1)))

    out_img = img.parent / f'{img.stem.split("_")[0]}.webp'
    im.save(out_img, quality=90, method=6)


class Args(argparse.Namespace):
    path     : Path
    tolerance: int


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="crop image")
    parser.add_argument('path', type=Path, help="image path")
    parser.add_argument('tolerance', type=int, nargs='?', default=0, help="tolerance")
    args = parser.parse_args(namespace=Args())

    crop_to_content(args.path, args.tolerance)
    print(":: done")
