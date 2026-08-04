#! /bin/env python3

import csv
import fitz
from pathlib import Path
from PIL import Image
import re
import shutil

from common import copy_region, lut_trim, read_ini, SetAction, SetProcessor, strip_images

from pdf_utils import calc_dpi, collect_images, extract_page, render_page, render_xref

from waifu2x import apply_waifu2x_spec

PREVIEW_WIDTH = 704


def read_image_specs(path: Path) -> dict:
    config = read_ini(path / 'info.ini')
    return {k: v for k, v in config.items() if k.startswith('image') and not k.startswith('images')}


def do_export(path: Path, verbose: bool, notify):
    assert EXPORT.out_dir

    specs = read_image_specs(path)
    if len(specs) == 0:
        notify("skipped (no image specs in config)")
        return

    notify("applying")
    out_dir = path / EXPORT.out_dir

    for key, spec in specs.items():
        match = re.match(r'([^[]+)\[([^]]+)\]', spec)
        if match is None:
            raise ValueError(f"invalid image spec: {spec}")
        pdf = match[1]
        doc = fitz.open(path / pdf)

        match = re.fullmatch(r'(\d+)?(?:/(\d+(?:,\d+)*))?(?:(:)(-)?(\d+)?(?::(\d+)?(?::(\d+)?)?)?)?', match[2])
        if match is None:
            raise ValueError(f"invalid image spec: {spec}")

        page_num = int(match[1]) if match[1] is not None else None
        make_half = match[2] is not None and match[2] == '2'
        extract = match[3] is None
        exclude_xref = match[4] is not None
        xref = int(match[5]) if match[5] is not None else None
        dpi_forced = int(match[6]) if match[6] is not None else None
        crop_tolerance_pct = int(match[7]) if match[7] is not None else 2

        region = None
        if match[2] is not None and not make_half:
            region = [int(x) for x in match[2].split(',')]
            if len(region) % 2 != 0:
                raise ValueError(f"region {region} length is odd")
            region = list(zip(region[::2], region[1::2]))

        stem = key.split('.')[1] if '.' in key else f'cover{key.removeprefix("image")}'

        notify(f"{'extracting' if extract else 'rendering'} {pdf:>20}, page={page_num}, "
               f"xref={'-' if exclude_xref else ''}{xref}")

        if extract and page_num:
            img = extract_page(doc, page_num, out_dir / stem, force_png=make_half)
        elif xref and not exclude_xref:
            out_dir.mkdir(exist_ok=True)
            img = out_dir / f'{stem}.png'
            render_xref(doc, xref, doc.extract_image(xref)['smask'], img)
        elif page_num:
            page = doc[page_num - 1]
            images = collect_images(page, verbose)
            if xref:
                page.delete_image(xref)
                images = [row for row in images if row[1] != xref]
            dpi = dpi_forced or calc_dpi(images)
            img = out_dir / f'{stem}.png'
            render_page(page, dpi, img, verbose)
        else:
            raise ValueError(f"invalid image spec: {spec}")

        if make_half:
            im = Image.open(img)
            cropped = im.crop((im.size[0] / 2, 0, im.size[0], im.size[1]))
            cropped.save(img)
        elif region:
            src = Image.open(img)
            dst = Image.new("RGBA", src.size, (0, 0, 0, 0))
            copy_region(src, dst, region)
            dst.save(img)

        if img.suffix == '.png':
            im = Image.open(img)
            if im.has_transparency_data:
                alpha = im.getchannel('A').point(lut_trim(crop_tolerance_pct))
                if bbox := alpha.getbbox():
                    im.crop(bbox).save(img)


def do_waifu2x(path: Path, notify):
    assert EXPORT.out_dir and WAIFU2X.out_dir

    specs = read_image_specs(path)
    if len(specs) == 0:
        notify("skipped (no image specs in config)")
        return

    src_dir = path / EXPORT.out_dir
    if not src_dir.exists():
        raise ValueError(f"source directory '{src_dir.name}' does not exist")

    out_dir = path / WAIFU2X.out_dir
    config = read_ini(path / 'info.ini')
    waifu2x_spec = config.get('images_waifu2x', '1')
    notify(f"applying (images_waifu2x={waifu2x_spec})")

    apply_waifu2x_spec(list(src_dir.glob('*.*')), out_dir, waifu2x_spec, notify)


def do_preview(path: Path, notify):
    assert WAIFU2X.out_dir and PREVIEW.out_dir

    src_dirs = [path / WAIFU2X.out_dir, path / 'images-manual']
    if not src_dirs[0].exists() and not src_dirs[1].exists():
        raise ValueError(f"none of source directories {[x.name for x in src_dirs]} does not exist")

    out_dir = path / PREVIEW.out_dir
    out_dir.mkdir()

    notify("applying")

    for src_dir in src_dirs:
        for img in src_dir.glob('*.*'):
            with Image.open(img) as im:
                im = im.convert('RGBA' if im.has_transparency_data else 'RGB')
                im.thumbnail((PREVIEW_WIDTH, 10_000), Image.Resampling.LANCZOS)  # large height to resize by width
                im.save(out_dir / f"{img.stem}.webp", quality=90, method=6)


def do_finish(path: Path, notify):
    assert WAIFU2X.out_dir and PREVIEW.out_dir and FINISH.out_dir

    notify("applying")

    src_dirs = [path / WAIFU2X.out_dir, path / 'images-manual']
    if not src_dirs[0].exists() and not src_dirs[1].exists():
        raise ValueError(f"none of source directories {[x.name for x in src_dirs]} does not exist")
    pv_dir = path / PREVIEW.out_dir
    if not pv_dir.exists():
        raise ValueError(f"preview directory '{pv_dir.name}' does not exist")

    strip_images(path.glob('images-*'))

    out_dir = path / FINISH.out_dir
    out_dir.mkdir()
    for src_dir in src_dirs:
        for img in src_dir.glob('*.*'):
            shutil.copy2(img, out_dir / img.name)

    out_pv_dir = out_dir / 'preview'
    out_pv_dir.mkdir()
    for img in pv_dir.glob('*.*'):
        shutil.copy2(img, out_pv_dir / img.name)

    rows = []
    for img in out_dir.glob('*.*'):
        ts = img.stat().st_mtime_ns // 100
        with Image.open(img) as im:
            w, h = im.size

        pv_img = list(out_pv_dir.glob(f"{img.stem}.*"))
        if len(pv_img) > 1:
            raise ValueError(f"expected at most one image but found {pv_img}")
        elif pv_img:
            pv_name = pv_img[0].relative_to(out_dir).as_posix()
            pv_ts = pv_img[0].stat().st_mtime_ns // 100
            with Image.open(pv_img[0]) as preview:
                pv_w, pv_h = preview.size
        else:
            pv_name, pv_ts, pv_w, pv_h = None, None, None, None

        rows.append([img.name, w, h, ts, pv_name, pv_w, pv_h, pv_ts])

    out_csv = path / 'images.csv'
    with out_csv.open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerows(rows)


def do_all(run_other):
    run_other('export')
    run_other('waifu2x')
    run_other('preview')
    run_other('finish')


EXPORT = SetAction('export', 'images-original', do_export, "export images from PDF", aliases=['e'])
WAIFU2X = SetAction('waifu2x', 'images-waifu2x', do_waifu2x, "apply waifu2x to images", aliases=['w'])
PREVIEW = SetAction('preview', 'images-preview', do_preview, "create preview images", aliases=['v'])
FINISH = SetAction('finish', 'images', do_finish, "copy images to final directory, create images.csv", aliases=['f'])
ALL = SetAction('all', None, do_all, "run 'export' -> 'waifu2x' -> 'preview' -> 'finish'")


if __name__ == '__main__':
    SetProcessor.main("prepare the set images", [EXPORT, WAIFU2X, PREVIEW, FINISH, ALL])
