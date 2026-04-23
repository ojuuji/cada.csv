#! /bin/env python3

import argparse
from concurrent.futures import ProcessPoolExecutor
import fitz
from functools import partial
import math
from pathlib import Path
from PIL import Image
import re
import shutil
import statistics
import subprocess
import sys
from tabulate import tabulate

from common import read_ini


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
        return 'gray'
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


out_dirs = {
    'export': 'bom-original',
    'waifu2x': 'bom-waifu2x',
    'finish': 'bom',
}


def do_export(path: Path, config: dict, verbose: bool):
    spec = config['bom']
    match = re.fullmatch(r'(.+\.pdf)\[(\d+)(?:-(\d+))?\]', spec)
    if not match:
        raise ValueError(f"invalid BOM spec: {spec}")
    pdf = match.group(1)
    pages = range(int(match.group(2)), int(match.group(3) or match.group(2)) + 1)

    doc = fitz.open(path / pdf)
    images = [img for page_num in pages for img in collect_images(doc[page_num - 1], verbose)]
    bom = path / out_dirs['export']

    if config.get('pieces_extracted', '0') == 'n/a' and '1' != config.get('bom_force_export', '0'):
        extract_bom(doc, pages, bom)
    else:
        forced_dpi = int(config.get('bom_dpi_forced', '0'))
        dpi = forced_dpi or calc_dpi([row[7] for row in images])
        clip = None
        if clip_spec := config.get('bom_clip', None):
            match = re.fullmatch(r'(\d+),(\d+),(\d+),(\d+)', clip_spec)
            if not match:
                raise ValueError(f"invalid bom_clip value: {clip_spec}")
            clip = (int(match.group(1)), int(match.group(2)), int(match.group(3)), int(match.group(4)))
        render_bom(doc, pages, dpi, clip, bom, verbose)

    report = bom / 'images.txt'
    headers = ["page", "xref", "smask", "width", "height", "color", "enc", "x_dpi", "y_dpi"]
    report.write_text(tabulate(images, headers=headers, floatfmt='.0f'))


def do_waifu2x(path: Path, config: dict):
    source = path.joinpath(out_dirs['export'])
    if not source.exists():
        raise ValueError(f"source directory {repr(source)} does not exist")

    target = path / out_dirs['waifu2x']
    noise_level = config.get('bom_waifu2x', '1')

    if noise_level == '0':
        target.mkdir()
        for img in source.glob('p*'):
            shutil.copy(img, target / img.name)
    else:
        target_list = target.with_suffix('.txt')
        target_list.write_text('\n'.join(img.as_posix() for img in source.glob('p*')))

        subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', target_list, '-o', target,
                        '--method', 'noise', '--style', 'art_scan', '--noise-level', noise_level])
        target_list.unlink()


def do_finish(path: Path):
    source = path / out_dirs['waifu2x']
    if not source.exists():
        raise ValueError(f"source directory {repr(source)} does not exist")

    target = path / out_dirs['finish']
    target.mkdir()
    for img in source.glob('p*'):
        shutil.copy2(img, target / img.name)


def process_dir(path: Path, command: str, reset: bool, verbose: bool):
    try:
        print(f":: {command} {path.as_posix()}")

        config = read_ini(path / 'info.ini')
        spec = config['bom']
        if spec == 'n/a':
            print(":: skipped (bom=n/a)")
            return

        if command == 'all':
            process_dir(path, 'export', reset, verbose)
            process_dir(path, 'waifu2x', reset, verbose)
            process_dir(path, 'finish', reset, verbose)
            return

        out_dir = path / out_dirs[command]
        if out_dir.exists():
            if not reset:
                print(f":: skipped ({out_dirs[command]} already exists)")
                return
            shutil.rmtree(out_dir)

        if command == 'export':
            do_export(path, config, verbose)
        elif command == 'waifu2x':
            do_waifu2x(path, config)
        elif command == 'finish':
            do_finish(path)

    except Exception as e:
        raise ValueError(f"error processing {path}") from e


class Args(argparse.Namespace):
    command : str
    dirs    : list[Path]
    parallel: bool = False
    reset   : bool = False
    verbose : bool = False


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="prepare bom images", add_help=False)
    parser.add_argument('--parallel', action='store_true', help="parallelize execution")
    parser.add_argument('--reset', action='store_true', help="remove existing bom directory")
    parser.add_argument('--verbose', action='store_true', help="print additional info")

    subparsers = parser.add_subparsers(dest='command', required=True)
    export_parser = subparsers.add_parser('export')
    waifu2x_parser = subparsers.add_parser('waifu2x')
    finish_parser = subparsers.add_parser('finish')
    all_parser = subparsers.add_parser('all')
    for subparser in subparsers.choices.values():
        subparser.add_argument('dirs', type=Path, nargs='+', metavar='dir', help="directory of the set")

    args = parser.parse_args(namespace=Args())

    if args.parallel:
        with ProcessPoolExecutor() as executor:
            fn = partial(process_dir, command=args.command, reset=args.reset, verbose=args.verbose)
            list(executor.map(fn, args.dirs))
    else:
        for path in args.dirs:
            process_dir(path, args.command, args.reset, args.verbose)

    print(":: done")
