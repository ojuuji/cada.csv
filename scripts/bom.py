#! /bin/env python3

import csv
import fitz
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw
import re
import shutil
import statistics
import subprocess
import sys
from tabulate import tabulate
import tempfile

from common import get_bom, read_ini, SetAction, SetProcessor, strip_images

PREVIEW_WIDTH = 700


def render_bom_page(page: fitz.Page, dpi: int, dst: Path, verbose: bool):
    # Calculate exact pixel dimensions at target DPI
    exact_w = page.rect.width * dpi / 72
    exact_h = page.rect.height * dpi / 72

    # Round up to nearest integer
    target_w = round(exact_w)
    target_h = round(exact_h)

    # Calculate matrix that gives exactly those pixel dimensions
    scale_x = target_w / page.rect.width
    scale_y = target_h / page.rect.height
    matrix = fitz.Matrix(scale_x, scale_y)

    pix = page.get_pixmap(matrix=matrix)
    dst.parent.mkdir(exist_ok=True)
    pix.save(dst)

    if verbose:
        print(f"  exact dimensions: {exact_w} x {exact_h}")
        print(f"  target dimensions: {target_w} x {target_h}")
        print(f"  actual dimensions: {pix.width} x {pix.height}")
        print(f"  rough scale: {dpi / 72} x {dpi / 72}")
        print(f"  calculated scale: {scale_x} x {scale_y}")


def colorspace(name):
    if name == 'DeviceCMYK':
        return 'cmyk'
    if name == 'DeviceRGB':
        return 'rgb'
    if name == 'ICCBased':
        return 'icc'
    if name == 'Indexed':
        return 'index'
    raise ValueError(f"unknown colorspace name: {name}")


def encoder(name):
    if name == 'DCTDecode':
        return 'jpeg'
    if name == 'FlateDecode':
        return 'image'
    if name == 'JPXDecode':
        return 'jpx'
    raise ValueError(f"unknown encoder name: {name}")


def collect_images(page: fitz.Page, verbose: bool) -> list:
    images = []

    for img in page.get_images(full=True):
        if verbose:
            print(img)
        xref = img[0]
        rects = page.get_image_rects(xref, transform=True)
        if not rects:
            print(f":: FYI: no rects for page {page.number} image {xref}")
            continue
        if verbose:
            print(f"  {rects}")
        transform = rects[0][1]
        w, h = img[2], img[3]
        x_dpi = w / math.sqrt(transform.a ** 2 + transform.b ** 2) * 72
        y_dpi = h / math.sqrt(transform.c ** 2 + transform.d ** 2) * 72

        images.append([page.number, xref, img[1], w, h, colorspace(img[5]), encoder(img[8]), x_dpi, y_dpi])
        if verbose:
            print(f"  dpi: {x_dpi} x {y_dpi}")

    return images


def calc_dpi(dpi_values: list[float]) -> int:
    dpi_min = min(dpi_values)
    diff = 1.1  # consider up to 10% larger
    mean = round(statistics.mean(dpi for dpi in dpi_values if dpi <= dpi_min * diff))

    if 95 <= mean <= 110:
        return 100
    if 145 <= mean <= 160:
        return 150
    if 195 <= mean <= 210:
        return 200
    if 295 <= mean <= 310:
        return 300

    raise ValueError(f"unexpected dpi mean value: {mean}")


def render_bom(doc: fitz.Document, pages: range, dpi: int, clip: tuple | None, bom: Path, verbose: bool):
    page_digits = len(str(pages[-1]))

    for page_num in pages:
        page = doc[page_num - 1]
        png = bom / f'p{page_num:0{page_digits}d}-{dpi}dpi.png'
        render_bom_page(page, dpi, png, verbose)
        if clip is not None:
            img = Image.open(png)
            cropped = img.crop(clip)
            cropped.save(png)


def extract_bom(doc: fitz.Document, pages: range, bom: Path):
    page_digits = len(str(pages[-1]))

    for page_num in pages:
        page = doc[page_num - 1]
        images = page.get_images()
        if len(images) != 1:
            raise ValueError(f"expected single image to extract but found {len(images)}")

        data = doc.extract_image(images[0][0])
        # Prefer the original format unless it causes problems:
        #   - jpx is unsupported by major browsers
        #   - cmyk causes color issues in Pillow while fitz handles this well
        if data['ext'] == 'jpx' or data['cs-name'] == 'DeviceCMYK':
            img = fitz.Pixmap(data['image'])
            if img.colorspace and img.colorspace.n > 3:
                img = fitz.Pixmap(fitz.csRGB, img)
            data['image'] = img.tobytes()
            path = bom / f'p{page_num:0{page_digits}d}-ext.png'
        else:
            path = bom / f'p{page_num:0{page_digits}d}-ext.{data['ext']}'

        bom.mkdir(exist_ok=True)
        path.write_bytes(data['image'])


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
        extract_bom(doc, bom.pages, bom_dir)
    else:
        dpi = bom.dpi_forced or calc_dpi([row[7] for row in images])
        render_bom(doc, bom.pages, dpi, bom.clip, bom_dir, verbose)

    report = bom_dir / 'images.txt'
    headers = ["page", "xref", "smask", "width", "height", "color", "enc", "x_dpi", "y_dpi"]
    report.write_text(tabulate(images, headers=headers, floatfmt='.0f'))


# bom_waifu2x spec:  <rule>;...
# where <rule> spec: <noise_level>[:<img>[:x0,y0,x1,y1[,..]]]
# where 2 points means rectangle, 2+ - polygon
BomWaifu2xSpec = dict[Path, list[tuple[int, list[tuple[int, int]] | None]]]


def parse_bom_waifu2x(src_dir: Path, spec: str) -> BomWaifu2xSpec:
    parsed: BomWaifu2xSpec = {img: [] for img in src_dir.glob('p*')}
    for rule in spec.split(';'):
        parts = rule.split(':')
        if len(parts) > 3:
            raise ValueError(f"invalid bom_waifu2x rule: {rule}")
        if parts[0] not in ['1', '2', '3']:
            raise ValueError(f"invalid noise level in bom_waifu2x rule: {rule}")
        noise_level = int(parts[0])

        points = None
        if len(parts) == 3:
            if not re.fullmatch(r'(\d+,)+\d+', parts[2]):
                raise ValueError(f"invalid rect/polygon in bom_waifu2x rule: {rule}")
            xy = [int(p) for p in parts[2].split(',')]
            if len(xy) % 2 != 0:
                raise ValueError(f"odd number of numbers in rect/polygon in bom_waifu2x rule: {rule}")
            points = list(zip(xy[::2], xy[1::2]))

        if len(parts) == 1:
            for value in parsed.values():
                value.append((noise_level, points))
        elif value := next((v for k, v in parsed.items() if k.stem == parts[1]), None):
            value.append((noise_level, points))
        else:
            raise ValueError(f"invalid img in bom_waifu2x rule: {rule}")
    return parsed


def apply_waifu2x(src: Path, noise_level: int, notify) -> Image.Image:
    notify(f"applying waifu2x noise_level={noise_level} to {src.as_posix()}")
    temp_file = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
    temp_path = Path(temp_file.name)
    temp_file.close()

    subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', src, '-o', temp_path,
                    '--method', 'noise', '--style', 'art_scan', '--noise-level', str(noise_level)])
    with Image.open(temp_path) as im:
        im.load()
    temp_path.unlink()

    return im


def copy_region(src: Image.Image, dst: Image.Image, points: list[tuple[int, int]]):
    if len(points) < 2:
        raise ValueError("at least 2 points are required")

    mask = Image.new('L', src.size, 0)
    draw = ImageDraw.Draw(mask)

    if len(points) == 2:
        draw.rectangle(points, fill=255)
    else:
        draw.polygon(points, fill=255)

    dst.paste(src, (0, 0), mask)


def apply_waifu2x_spec(src_dir: Path, out_dir: Path, spec: str, notify):
    rules = parse_bom_waifu2x(src_dir, spec)
    sources: dict[tuple[Path, int], Image.Image] = {}
    targets = {src: Image.open(src) for src in src_dir.glob('p*')}
    for source_path, source_rules in rules.items():
        target = targets[source_path]
        notify(f"applying bom_waifu2x {source_rules} to {source_path.stem}")
        for source_rule in source_rules:
            source_key = (source_path, source_rule[0])
            if source_key not in sources:
                sources[source_key] = apply_waifu2x(source_path, source_rule[0], notify)
            source = sources[source_key]
            points = source_rule[1] or [(0, 0), source.size]
            copy_region(source, target, points)

    out_dir.mkdir()
    for source_path, im in targets.items():
        im.save(out_dir / source_path.name)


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

    if waifu2x_spec == '0':
        out_dir.mkdir()
        for img in src_dir.glob('p*'):
            shutil.copy(img, out_dir / img.name)
    elif waifu2x_spec in ['1', '2', '3']:
        target_list = out_dir.with_suffix('.txt')
        target_list.write_text('\n'.join(img.as_posix() for img in src_dir.glob('p*')))

        subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', target_list, '-o', out_dir,
                        '--method', 'noise', '--style', 'art_scan', '--noise-level', waifu2x_spec])
        target_list.unlink()
    else:
        apply_waifu2x_spec(src_dir, out_dir, waifu2x_spec, notify)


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
            im.save(out_dir / f"{img.stem.split('-', 1)[0]}.webp", quality=90, method=6)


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


EXPORT = SetAction('export', 'bom-original', do_export, "export original BOM pages", aliases=['e'])
WAIFU2X = SetAction('waifu2x', 'bom-waifu2x', do_waifu2x, "apply waifu2x to images", aliases=['w'])
PREVIEW = SetAction('preview', 'bom-preview', do_preview, "create preview images", aliases=['v'])
FINISH = SetAction('finish', 'bom', do_finish, "copy images to final directory, create bom.csv", aliases=['f'])
ALL = SetAction('all', None, do_all, "run 'export' -> 'waifu2x' -> 'preview' -> 'finish'")


if __name__ == '__main__':
    SetProcessor.main("extract piece images", [EXPORT, WAIFU2X, PREVIEW, FINISH, ALL])
