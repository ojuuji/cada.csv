#! /bin/env python3

import csv
import fitz
import os
from pathlib import Path
from PIL import Image
import shutil

from common import get_bom, read_ini, SetAction, SetProcessor, strip_images

from pdf_utils import calc_dpi, collect_images, extract_page, render_page, save_images_report, strip_page

from waifu2x import apply_waifu2x_spec

PREVIEW_WIDTH = 880


def render_bom(doc: fitz.Document, pages: range, dpi: int, clip: tuple | None, bom: Path, verbose: bool):
    page_digits = len(str(pages[-1]))

    for page_num in pages:
        page = doc[page_num - 1]
        png = bom / f'p{page_num:0{page_digits}d}-{dpi}dpi.png'
        render_page(page, dpi, png, verbose)
        if clip is not None:
            img = Image.open(png)
            cropped = img.crop(clip)
            cropped.save(png)


def extract_bom(doc: fitz.Document, pages: range, clip: tuple | None, bom: Path):
    page_digits = len(str(pages[-1]))

    for page_num in pages:
        if clip is None:
            extract_page(doc, page_num, bom / f'p{page_num:0{page_digits}d}-ext')
        else:
            png = extract_page(doc, page_num, bom / f'p{page_num:0{page_digits}d}-ext', True)
            img = Image.open(png)
            cropped = img.crop(clip)
            cropped.save(png)


def do_export(path: Path, verbose: bool, notify):
    assert EXPORT.out_dir

    config = read_ini(path / 'info.ini')
    bom = get_bom(config)
    if bom is None:
        notify("skipped (bom=n/a)")
        return
    notify("applying")

    doc = fitz.open(path / bom.pdf)
    images = [img for page_num in bom.pages for img in collect_images(doc[page_num - 1], verbose)]
    bom_dir = path / EXPORT.out_dir

    if config.get('pieces_extracted', '0') == 'n/a' and '1' != config.get('bom_force_export', '0'):
        extract_bom(doc, bom.pages, bom.clip, bom_dir)
    else:
        dpi = bom.dpi_forced or calc_dpi(images)
        render_bom(doc, bom.pages, dpi, bom.clip, bom_dir, verbose)

    save_images_report(images, bom_dir / 'images.txt')


def do_waifu2x(path: Path, notify):
    assert EXPORT.out_dir and WAIFU2X.out_dir

    config = read_ini(path / 'info.ini')
    if get_bom(config) is None:
        notify("skipped (bom=n/a)")
        return

    src_dir = path / EXPORT.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory '{src_dir.name}' does not exist")

    out_dir = path / WAIFU2X.out_dir
    waifu2x_spec = config.get('bom_waifu2x', '1')
    notify(f"applying (bom_waifu2x={waifu2x_spec})")

    apply_waifu2x_spec(list(src_dir.glob('p*')), out_dir, waifu2x_spec, notify)


def do_preview(path: Path, notify):
    assert WAIFU2X.out_dir and PREVIEW.out_dir

    config = read_ini(path / 'info.ini')
    if get_bom(config) is None:
        notify("skipped (bom=n/a)")
        return

    src_dir = path / WAIFU2X.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory '{src_dir.name}' does not exist")

    out_dir = path / PREVIEW.out_dir
    out_dir.mkdir()

    notify("applying")

    for img in src_dir.glob('p*'):
        with Image.open(img) as im:
            im = im.convert('RGB')
            im.thumbnail((PREVIEW_WIDTH, 10_000), Image.Resampling.LANCZOS)  # large height to resize by width
            im.save(out_dir / f"{img.stem.split('-', 1)[0]}.webp", quality=85, method=6)


def export_page_range(pdf: Path, pages: range, out_dir: Path):
    with fitz.open(pdf) as src:
        with fitz.open() as dst:
            dst.insert_pdf(src, from_page=pages[0] - 1, to_page=pages[-1] - 1)
            name = f'{pdf.stem}[{pages.start}{f"-{pages.stop - 1}" if len(pages) > 1 else ""}].pdf'
            dst.set_metadata({})
            dst.save(out_dir / name, garbage=4, deflate=True, clean=True, no_new_id=True)

            st = pdf.stat()
            os.utime(out_dir / name, ns=(st.st_atime_ns, st.st_mtime_ns))


def do_finish(path: Path, notify):
    assert WAIFU2X.out_dir and PREVIEW.out_dir and FINISH.out_dir

    bom = get_bom(read_ini(path / 'info.ini'))
    if bom is None:
        notify("skipped (bom=n/a)")
        return
    notify("applying")

    src_dir = path / WAIFU2X.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory '{src_dir.name}' does not exist")
    pv_dir = path / PREVIEW.out_dir
    if not pv_dir.exists():
        raise ValueError(f"preview directory '{pv_dir.name}' does not exist")

    strip_images(path.glob('bom-*'))

    out_dir = path / FINISH.out_dir
    out_dir.mkdir()
    for img in src_dir.glob('p*'):
        shutil.copy2(img, out_dir / img.name)

    out_pv_dir = out_dir / 'preview'
    out_pv_dir.mkdir()
    for img in pv_dir.glob('p*'):
        shutil.copy2(img, out_pv_dir / img.name)

    rows = []
    for img in out_dir.glob('p*.*'):
        ts = img.stat().st_mtime_ns // 100
        with Image.open(img) as im:
            w, h = im.size

        pv_img = list(out_pv_dir.glob(f"{img.stem.split('-', 1)[0]}.*"))
        if len(pv_img) != 1:
            raise ValueError(f"expected single image but found {pv_img}")
        pv_img = pv_img[0]
        pv_ts = pv_img.stat().st_mtime_ns // 100
        with Image.open(pv_img) as preview:
            pv_w, pv_h = preview.size

        rows.append([img.name, w, h, ts, pv_img.relative_to(out_dir).as_posix(), pv_w, pv_h, pv_ts])

    out_csv = path / 'bom.csv'
    with out_csv.open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerows(rows)

    export_page_range(path / bom.pdf, bom.pages, out_dir)


def do_all(run_other):
    run_other('export')
    run_other('waifu2x')
    run_other('preview')
    run_other('finish')


def do_nobg(path: Path, verbose: bool, notify):
    assert NOBG.out_dir

    config = read_ini(path / 'info.ini')
    bom = get_bom(config)
    if bom is None:
        notify("skipped (bom=n/a)")
        return
    if config.get('pieces_extracted', '0') == 'n/a' or '1' == config.get('bom_force_export', '0'):
        notify("skipped (no separate piece images)")
        return
    notify("applying")

    doc = fitz.open(path / bom.pdf)
    out_dir = path / NOBG.out_dir
    out_dir.mkdir()

    page_digits = len(str(bom.pages[-1]))

    for page_num in bom.pages:
        strip_page(doc, page_num, 1, True, out_dir / f'p{page_num:0{page_digits}d}.png')


EXPORT = SetAction('export', 'bom-original', do_export, "export original BOM pages", aliases=['e'])
WAIFU2X = SetAction('waifu2x', 'bom-waifu2x', do_waifu2x, "apply waifu2x to images", aliases=['w'])
PREVIEW = SetAction('preview', 'bom-preview', do_preview, "create preview images", aliases=['v'])
FINISH = SetAction('finish', 'bom', do_finish, "copy images to final directory, create bom.csv", aliases=['f'])
ALL = SetAction('all', None, do_all, "run 'export' -> 'waifu2x' -> 'preview' -> 'finish'")
NOBG = SetAction('nobg', 'bom-nobg', do_nobg, "export BOM pages without background", aliases=['b'])


if __name__ == '__main__':
    SetProcessor.main("extract piece images", [EXPORT, WAIFU2X, PREVIEW, FINISH, ALL, NOBG])
