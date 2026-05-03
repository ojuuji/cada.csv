#! /bin/env python3

import csv
from functools import cache
import os
from pathlib import Path
from PIL import Image
from rembg import new_session, remove
import shutil
from tqdm import tqdm

from common import lut_trim, read_ini, SetAction, SetProcessor


@cache
def lut_thresh():  # LUT for: u <= 0.05 ? 0 : u >= 0.95 ? 1 : u
    return [0 if v <= int(0.05 * 255) else (255 if v >= int(0.95 * 255) else v) for v in range(256)]


@cache
def lut_hl():
    return [255 if 0 < v < 255 else 0 for v in range(256)]


def do_rembg(path: Path, notify):
    config = read_ini(path / 'info.ini')
    if config.get('pieces_exported', '') == 'n/a':
        notify("skipped (pieces_exported=n/a)")
        return

    src_dir = path / 'pieces-exported-original'
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    model = os.environ.get('CC_REMBG_MODEL', 'bria-rmbg')
    session = new_session(model)

    out_dir = path / f'pieces-exported-rembg-{model.split("-")[0]}'
    out_dir.mkdir(exist_ok=True)

    notify(f"applying, outdir={out_dir.name}, model={model}")

    img_files = list(src_dir.glob('*.png'))
    for img in tqdm(img_files, desc="Images", ncols=80):
        out_img = out_dir / img.name
        if not out_img.exists():
            data = remove(img.read_bytes(), session=session)
            assert isinstance(data, bytes)
            out_img.write_bytes(data)


def do_bite(path: Path, notify):
    assert BITE.out_dir

    notify("applying")

    src_dir = path / 'pieces-exported-original'
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    out_dir = path / BITE.out_dir
    out_dir.mkdir()

    for img in src_dir.glob('*.png'):
        with Image.open(img) as im:
            im = im.convert('RGBA')
            im.putpixel((0, 0), (0, 0, 0, 0))
            im.save(out_dir / img.name)


def do_thresh(path: Path, notify):
    """rembg leaves lots of valid areas with almost opaque pixels (opacity=254)
    and makes 1px wide halo with almost transparent pixels (opacity=~1)."""

    src_dir = path / 'pieces-exported-waifu2x'
    if not src_dir.exists():
        src_dirs = list(path.glob('pieces-exported-rembg-*-edited'))
        if len(src_dirs) > 1:
            raise ValueError(f"multiple rembg-*-edited directories: {src_dirs}")
        elif len(src_dirs) == 0:
            src_dirs = list(path.glob('pieces-exported-rembg-*'))
            if len(src_dirs) > 1:
                raise ValueError(f"multiple rembg-* directories: {src_dirs}")
        if len(src_dirs) == 0:
            raise ValueError("source directory pieces-exported-rembg-* not found")
        src_dir = src_dirs[0]

    notify(f"applying, srcdir={src_dir.name}")

    assert THRESH.out_dir
    out_dir = path / THRESH.out_dir
    out_dir.mkdir()

    for img in src_dir.glob('*.png'):
        r, g, b, a = Image.open(img).split()
        Image.merge('RGBA', (r, g, b, a.point(lut_thresh()))).save(out_dir / img.name)


def do_trim(path: Path, notify):
    assert THRESH.out_dir and TRIM.out_dir
    src_dir = path / THRESH.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    notify("applying")

    src_map1 = {p.name: p for p in (path / THRESH.out_dir).glob('*.png')}
    src_map2 = {p.name: p for p in (path / 'pieces-exported-manual').glob('*.png')}
    if dupes := src_map1.keys() & src_map2.keys():
        raise ValueError(f"{THRESH.out_dir} and pieces-exported-manual intersect: {sorted(dupes)}")
    src_images = [*src_map1.values(), *src_map2.values()]
    if len(src_images) == 0:
        raise ValueError("no source images found for trimming")

    out_dir_sharp = path / f"{TRIM.out_dir}-sharp"
    if out_dir_sharp.exists():
        shutil.rmtree(out_dir_sharp)

    out_dir = path / TRIM.out_dir
    out_dir.mkdir()

    make_sharp = read_ini(path / 'info.ini').get('pieces_extracted', '') != 'n/a'
    if make_sharp:
        out_dir_sharp.mkdir()

    for src in src_images:
        img = Image.open(src)
        alpha = img.getchannel('A')
        if bbox := alpha.getbbox():
            img.crop(bbox).save(out_dir / src.name)
        else:
            shutil.copy(src, out_dir / src.name)

        if make_sharp:
            box30 = alpha.point(lut_trim(30)).getbbox()
            img.crop(box30).save(out_dir_sharp / src.name)


def do_rename(path: Path, verbose: bool, notify):
    assert TRIM.out_dir and RENAME.out_dir

    notify("applying")

    src_dir = path / TRIM.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    make_sharp = read_ini(path / 'info.ini').get('pieces_extracted', '') != 'n/a'
    if make_sharp:
        src_dir_sharp = path / f"{TRIM.out_dir}-sharp"
        if not src_dir_sharp.exists():
            raise ValueError(f"source directory {src_dir_sharp.name} does not exist")

    src_files = list(src_dir.glob('*.png'))
    csv_pieces = [row[1] for row in csv.reader((path / 'inventory.csv').read_text(encoding='utf-8').splitlines())]
    if len(src_files) != len(csv_pieces):
        raise ValueError(f"piece count in csv ({len(csv_pieces)}) and {TRIM.out_dir} ({len(src_files)}) is different")

    out_dir = path / RENAME.out_dir
    out_dir.mkdir()

    out_dir_sharp = path / f'{RENAME.out_dir}-trimmed-sharp-renamed'
    if make_sharp:
        if out_dir_sharp.exists():
            shutil.rmtree(out_dir_sharp)
        out_dir_sharp.mkdir()

    for src, piece_num in zip(src_files, csv_pieces):
        shutil.copy(src, out_dir / f'{piece_num}.png')
        if make_sharp:
            shutil.copy(src_dir_sharp / src.name, out_dir_sharp / f'{piece_num}.png')  # type: ignore
        if verbose:
            print(f":: {src.name} -> {piece_num}.png")

    ready_count = len(list(out_dir.glob('*.png')))
    if ready_count != len(csv_pieces):
        raise ValueError(f"final num of files ({ready_count}) does not match the expected one ({len(csv_pieces)})")

    out_dir_hl = path / f'{RENAME.out_dir}-hl'
    if out_dir_hl.exists():
        shutil.rmtree(out_dir_hl)
    out_dir_hl.mkdir()

    for src in src_files:
        img = Image.open(src)
        alpha = img.getchannel('A')
        mask = alpha.point(lut_hl())
        mag = Image.new('RGBA', img.size, (255, 0, 255, 255))  # magenta
        Image.composite(mag, img, mask).save(out_dir_hl / src.name)


def do_all(run_other):
    run_other('thresh')
    run_other('trim')
    run_other('rename')


REMBG = SetAction('rembg', None, do_rembg, "apply rembg on the images", aliases=['g'])
BITE = SetAction('bite', 'pieces-exported-manual', do_bite, "remove (make transparent) pixel (0,0)", aliases=['b'])
THRESH = SetAction('thresh', 'pieces-exported-thresh', do_thresh, "apply alpha-thresholding to images", aliases=['s'])
TRIM = SetAction('trim', 'pieces-exported-trimmed', do_trim, "trim images", aliases=['m'])
RENAME = SetAction('rename', 'pieces-exported', do_rename, "rename images to final to piece_num's", aliases=['n'])
ALL = SetAction('all', None, do_all, "run 'thresh' -> 'trim' -> 'rename'")


if __name__ == '__main__':
    SetProcessor.main("export piece images", [REMBG, BITE, THRESH, TRIM, RENAME, ALL])
