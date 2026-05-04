#! /bin/env python3

import csv
import os
from pathlib import Path
from PIL import Image
import shutil

from common import read_ini, SetAction, SetProcessor, strip_images


def join_pieces(path: Path, out_dir: Path) -> int:
    def append_img(img: Path, type: str):
        with Image.open(img) as i:
            width, height = i.size
        ts = os.stat(img).st_mtime_ns // 100
        rows.append([img.name, type, width, height, ts])

    rows = []
    for img in path.glob('pieces-extracted/*.png'):
        out_img = out_dir / img.name
        shutil.copy2(img, out_img)
        append_img(out_img, 'extracted')

    for img in path.glob('pieces-exported/*.png'):
        out_img = out_dir / img.name
        if not out_img.exists():
            shutil.copy2(img, out_img)
            append_img(out_img, 'exported')

    rows = sorted(rows, key=lambda r: r[0])

    with (path / 'pieces.csv').open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerows(rows)

    return len(rows)


def verify_manual(path: Path) -> int:
    with (path / 'inventory.csv').open() as file:
        piece_nums = [row[1] for row in csv.reader(file)]
    img_names = [p.name for p in path.glob('pieces-exported-trimmed/*.png')]
    if len(piece_nums) != len(img_names):
        raise ValueError(f"piece count in inventory.csv ({len(piece_nums)}) and "
                         f"pieces-exported-trimmed ({len(img_names)}) is different")

    map = {f'{key}.png': value for key, value in zip(piece_nums, img_names)}
    non_manual = []
    num_exported = 0
    with (path / 'pieces.csv').open() as file:
        reader = csv.reader(file)
        for row in reader:
            if row[1] == 'exported':
                num_exported = num_exported + 1
                img_path = path / 'pieces-exported-manual' / map[row[0]]
                if not img_path.exists():
                    non_manual.append(img_path.name)
    if non_manual:
        raise ValueError(f"non-manually exported piece images detected: {sorted(non_manual)}")

    return num_exported


def do_join(path: Path, notify):
    assert JOIN.out_dir

    config = read_ini(path / 'info.ini')
    for suffix in ['extracted', 'exported']:
        if (config.get(f'pieces_{suffix}', '') == '1') != (path / f'pieces-{suffix}').exists():
            raise ValueError(f"pieces_{suffix}={config.get(f'pieces_{suffix}', None)} in config but pieces-{suffix}"
                             f" directory {'exists' if (path / f'pieces-{suffix}').exists() else 'does not exist'}")

    if not (path / 'pieces-extracted').exists() and not (path / 'pieces-exported').exists():
        notify("skipped (no exported/extracted pieces)")
        return

    strip_images(path.glob('pieces-*'))

    out_dir = path / JOIN.out_dir
    out_dir.mkdir()

    num_total = join_pieces(path, out_dir)

    if config.get('pieces_extracted', '') == '1':
        num_exported = verify_manual(path)
        notify(f"done ({num_total} total, {num_exported} exported, {num_total - num_exported} extracted)")
    else:
        notify(f"done ({num_total} total, has only exported pieces)")


JOIN = SetAction('join', 'pieces', do_join, "join piece-extracted and piece-exported")

if __name__ == '__main__':
    SetProcessor.main("join piece images", [JOIN])
