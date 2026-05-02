#! /bin/env python3

import fitz
import io
from pathlib import Path
from PIL import Image
import shutil
import subprocess
import sys

from common import get_bom, lut_trim, read_ini, SetAction, SetProcessor


def do_extract(path: Path, notify):
    assert EXTRACT.out_dir

    config = read_ini(path / 'info.ini')
    if config.get('pieces_extracted', '') == 'n/a':
        notify("skipped (pieces_extracted=n/a)")
        return
    bom = get_bom(config)
    if bom is None:
        notify("skipped (bom=n/a)")
        return

    doc = fitz.open(path / bom.pdf)
    page_len = len(str(bom.pages.stop - 1))
    xref_len = max([len(str(img[0])) for img in doc[bom.pages.stop - 2].get_images()])
    idx_len = len(str(sum(len(doc[page_num - 1].get_images()) for page_num in bom.pages) - 1))

    out_dir = path / EXTRACT.out_dir
    out_dir.mkdir(exist_ok=True)
    idx = 0

    for page_num in bom.pages:
        page = doc[page_num - 1]

        for img in page.get_images():
            pix = fitz.Pixmap(doc, img[0])
            if img[1] > 0:
                if pix.alpha:
                    raise ValueError(f"unexpected alpha channel in xref {img[0]} with smask")
                mask = fitz.Pixmap(doc, img[1])
                if mask.n != 1:
                    raise ValueError(f"unexpected number of channels {mask.n} in smask {img[1]}")
                if (mask.width, mask.height) != (pix.width, pix.height):
                    mask_img = Image.frombytes("L", (mask.width, mask.height), mask.samples)
                    mask_img = mask_img.resize((pix.width, pix.height), Image.LANCZOS)  # type: ignore
                    buf = io.BytesIO()
                    mask_img.save(buf, format='PNG')
                    mask = fitz.Pixmap(buf.getvalue())
                pix = fitz.Pixmap(pix, mask)
            if '/ColorSpace' in doc.xref_object(img[0], compressed=True):
                pix = fitz.Pixmap(fitz.csRGB, pix)
            if repr(pix.colorspace) != repr(fitz.csRGB):
                raise ValueError(f"unexpected colorspace {pix.colorspace} in xref {img[0]}")
            pix.save(out_dir / f"p-{idx:0{idx_len}d}-{page_num:0{page_len}d}-{img[0]:0{xref_len}d}.png")
            idx += 1

    if bom.pages.stop - bom.pages.start > 1:
        notify(f"[{bom.pages.start}-{bom.pages.stop - 1}]")
    else:
        notify(f"[{bom.pages.start}]")


def do_finalize(path: Path, notify):
    notify("applying")

    out_dir = path / 'pieces-extracted'
    if not out_dir.exists():
        raise ValueError(f"directory {out_dir.name} does not exist")

    for img in out_dir.glob('*-exported.png'):
        img.unlink()

    for img in out_dir.glob('*_p*.png'):
        target = img.with_name(f"{img.stem.split('_p', 1)[0]}.png")
        img.rename(target)


def do_trim(path: Path, notify):
    assert WAIFU2X.out_dir and TRIM.out_dir
    notify("applying")

    src_dir = path / WAIFU2X.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    out_dir = path / TRIM.out_dir
    out_dir.mkdir()

    out_dir_sharp = path / f"{TRIM.out_dir}-sharp"
    if out_dir_sharp.exists():
        shutil.rmtree(out_dir_sharp)
    out_dir_sharp.mkdir()

    for src in src_dir.glob('*.png'):
        with Image.open(src) as img:
            alpha = img.getchannel('A')
            box5 = alpha.point(lut_trim(5)).getbbox()
            box30 = alpha.point(lut_trim(30)).getbbox()
            img.crop(box5).save(out_dir / src.name)
            img.crop(box30).save(out_dir_sharp / src.name)


def diff_5_30(path: Path, src_dir: Path):
    config = read_ini(path / 'info.ini')
    if config.get('skip_5_30_diff', '0') == '1':
        return

    diffs = []
    for src in src_dir.glob('*.png'):
        with Image.open(src) as img:
            if 'A' not in img.getbands():
                raise ValueError(f"image {src.name} has no alpha")
            alpha = img.getchannel('A')
            box5 = alpha.point(lut_trim(5)).getbbox()
            box30 = alpha.point(lut_trim(30)).getbbox()
            assert box5 and box30, f"unexpectedly empty bounding box for {src.name}"
            if any(a - b > 2 for a, b in zip(box5, box30)):
                diffs.append(src.name)
    if diffs:
        raise ValueError(f"large difference between 5% and 30% bounding boxes in {diffs}")


def do_waifu2x(path: Path, notify):
    assert EXTRACT.out_dir and WAIFU2X.out_dir
    notify("applying")

    src_dir = path / f"{EXTRACT.out_dir}-edited"
    if not src_dir.exists():
        src_dir = path / EXTRACT.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory {src_dir.name} does not exist")

    diff_5_30(path, src_dir)

    out_dir = path / WAIFU2X.out_dir
    list_data = '\n'.join(img.as_posix() for img in src_dir.glob('*.png'))
    list_file = out_dir.with_suffix('.txt')
    list_file.write_text(list_data)
    subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', list_file, '-o', out_dir,
                    '--method', 'noise', '--style', 'art_scan', '--noise-level', '1'])
    list_file.unlink()


def do_all(run_other):
    run_other('waifu2x')
    run_other('trim')


EXTRACT = SetAction('extract', 'pieces-extracted-original', do_extract, "extract piece images from PDF", aliases=['e'])
WAIFU2X = SetAction('waifu2x', 'pieces-extracted-waifu2x', do_waifu2x, "apply waifu2x to images", aliases=['w'])
TRIM = SetAction('trim', 'pieces-extracted-trimmed', do_trim, "trim images", aliases=['m'])
ALL = SetAction('all', None, do_all, "run 'waifu2x' -> 'trim' i.e. what does not need manual review")
FINALIZE = SetAction('finalize', None, do_finalize, "finalize pieces-extracted dir after match_ssim", aliases=['f'])


if __name__ == '__main__':
    SetProcessor.main("extract piece images", [EXTRACT, WAIFU2X, TRIM, ALL, FINALIZE])
