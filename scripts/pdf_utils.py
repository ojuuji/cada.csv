#! /bin/env python3

import argparse
import fitz
import io
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import re
import statistics
from tabulate import tabulate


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


def collect_images(page: fitz.Page, verbose: bool = False) -> list:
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


def save_images_report(images: list, report: Path):
    headers = ["page", "xref", "smask", "width", "height", "color", "enc", "x_dpi", "y_dpi"]
    report.write_text(tabulate(images, headers=headers, floatfmt='.0f'))


def calc_dpi(images: list) -> int:
    dpi_values: list[float] = [row[7] for row in images]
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


def extract_xref(doc: fitz.Document, xref: int, base_path: Path, force_png: bool = False) -> Path:
    data = doc.extract_image(xref)
    # Prefer the original format unless it causes problems:
    #   - jpx is unsupported by major browsers
    #   - cmyk causes color issues in Pillow while fitz handles this well
    if force_png or data['ext'] == 'jpx' or data['cs-name'] == 'DeviceCMYK':
        img = fitz.Pixmap(data['image'])
        if img.colorspace and img.colorspace.n > 3:
            img = fitz.Pixmap(fitz.csRGB, img)
        data['image'] = img.tobytes()
        path = base_path.with_suffix('.png')
    else:
        path = base_path.with_suffix(f".{data['ext']}")

    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data['image'])

    return path


def extract_page(doc: fitz.Document, page_num: int, base_path: Path, force_png: bool = False) -> Path:
    page = doc[page_num - 1]
    images = page.get_images()
    if len(images) != 1:
        raise ValueError(f"expected single image to extract but found {len(images)}")
    if images[0][1]:
        raise ValueError(f"non-empty smask {images[0][1]} when extracting single page image xref {images[0][0]}")

    return extract_xref(doc, images[0][0], base_path, force_png)


def render_xref(doc: fitz.Document, xref: int, smask: int, png: Path):
    pix = fitz.Pixmap(doc, xref)
    if smask > 0:
        if pix.alpha:
            raise ValueError(f"unexpected alpha channel in xref {xref} with smask")
        mask = fitz.Pixmap(doc, smask)
        if mask.n != 1:
            raise ValueError(f"unexpected number of channels {mask.n} in smask {smask}")
        if (mask.width, mask.height) != (pix.width, pix.height):
            mask_img = Image.frombytes("L", (mask.width, mask.height), mask.samples)
            mask_img = mask_img.resize((pix.width, pix.height), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            mask_img.save(buf, format='PNG')
            mask = fitz.Pixmap(buf.getvalue())
        pix = fitz.Pixmap(pix, mask)
    if '/ColorSpace' in doc.xref_object(xref, compressed=True):
        pix = fitz.Pixmap(fitz.csRGB, pix)
    if repr(pix.colorspace) != repr(fitz.csRGB):
        raise ValueError(f"unexpected colorspace {pix.colorspace} in xref {xref}")
    pix.save(png)


def render_page(page: fitz.Page, dpi: int, dst: Path, verbose: bool):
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


def extract_all_images(doc: fitz.Document, out_dir: Path):
    xrefs = {}
    masks = []
    for xref in range(1, doc.xref_length()):
        if not doc.xref_is_stream(xref):
            continue

        obj = doc.xref_object(xref, compressed=False)
        if "/Subtype /Image" not in obj:
            continue

        info = doc.extract_image(xref)
        smask = info.get("smask", 0)
        xrefs[xref] = smask
        masks += [smask]

    for smask in masks:
        if smask in xrefs:
            del xrefs[smask]

    out_dir.mkdir(exist_ok=True)

    xref_len = len(str(doc.xref_length()))
    for xref, smask in xrefs.items():
        render_xref(doc, xref, smask, out_dir / f'{xref:0{xref_len}d}.png')


def extract_page_images(doc: fitz.Document, page_num: int, out_dir: Path):
    page = doc[page_num - 1]
    images = collect_images(page)

    out_dir.mkdir(exist_ok=True)
    save_images_report(images, out_dir / 'images.txt')

    xref_len = len(str(max(images, key=lambda i: i[1])[1]))
    for img in images:
        render_xref(doc, img[1], img[2], out_dir / f'{img[1]:0{xref_len}d}.png')


def strip_page_images(doc: fitz.Document, page_num: int, out_img: Path, dpi: int | None = None):
    page = doc[page_num - 1]
    images = collect_images(page)
    for img in images:
        page.delete_image(img[1])

    if dpi is None:
        dpi = calc_dpi(images)
    pix = page.get_pixmap(dpi=dpi)
    pix.save(out_img)


def strip_page(doc: fitz.Document, page_num: int, num_fills: int, strip_images, out_img: Path, dpi: int | None = None):
    dst = fitz.open()
    dst.insert_pdf(doc, from_page=page_num - 1, to_page=page_num - 1)
    page = dst[0]

    xref = page.get_contents()[0]
    content = dst.xref_stream(xref).decode("latin-1")  # type: ignore
    content = re.sub(r'\b[fBbsS]\*?\b', 'n', content, count=num_fills)
    # content = re.sub(r'n\*', 'n', content, count=num_fills)
    dst.update_stream(xref, content.encode("latin-1"))

    images = collect_images(page)
    if dpi is None:
        dpi = calc_dpi(images)

    if strip_images:
        for img in images:
            page.delete_image(img[1])

    pix = page.get_pixmap(alpha=True, dpi=dpi)
    pix.save(out_img)


def render_annotated(doc: fitz.Document, page_num: int, out_img: Path, dpi: int | None = None):
    page = doc[page_num - 1]
    images = collect_images(page)
    if dpi is None:
        dpi = calc_dpi(images)

    pix = page.get_pixmap(dpi=dpi)
    canvas = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=max(10, dpi // 10))
    scale = dpi / 72
    color = (255, 0, 0)

    for img in images:
        xref = img[1]
        for rect in page.get_image_rects(xref):
            box = [rect.x0 * scale, rect.y0 * scale, rect.x1 * scale, rect.y1 * scale]
            draw.rectangle(box, outline=color, width=2)

            label = str(xref)
            left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
            w, h = right - left, bottom - top
            x = box[0] + 2
            y = box[1] - h - 4
            if y < 0:
                y = box[1] + 2
            draw.rectangle([x - 2, y - 2, x + w + 2, y + h + 2], fill=(255, 255, 255), outline=color)
            draw.text((x - left, y - top), label, fill=color, font=font)

    canvas.save(out_img)


def group_page_images(images: list[Path]) -> dict[Path, dict[int, Path]]:
    groups: dict[Path, dict[int, Path]] = {}
    for img in images:
        m = re.fullmatch(r'(?:(?P<prefix>.+)-)?(?P<num>\d+)', img.stem)
        if not m:
            raise ValueError(f"unexpected image name: {img.as_posix()}")
        num = int(m['num'])
        if num < 1:
            raise ValueError(f"page number must be positive: {img.as_posix()}")

        name = f"{img.parent.name}-{m['prefix']}" if m['prefix'] else img.parent.name
        pages = groups.setdefault(img.parent.with_name(f'{name}.pdf'), {})
        if num in pages:
            raise ValueError(f"duplicate page {num}: {pages[num].as_posix()} and {img.as_posix()}")
        pages[num] = img

    return groups


def image_page_size(img_path: Path, dpi: int) -> tuple[float, float]:
    with Image.open(img_path) as img:
        return img.width * 72 / dpi, img.height * 72 / dpi


def make_pdf(pages: dict[int, Path], pdf: Path, dpi: int):
    sizes = {num: image_page_size(img, dpi) for num, img in pages.items()}
    width, height = sizes[min(sizes)]

    doc = fitz.open()
    for num in range(1, max(pages) + 1):
        if num in pages:
            width, height = sizes[num]
        page = doc.new_page(width=width, height=height)
        if num in pages:
            page.insert_image(page.rect, filename=pages[num])
    doc.save(pdf, garbage=3, deflate=True)


class Args(argparse.Namespace):
    command  : str
    pdf      : Path
    page_num : int
    num_fills: int
    dpi      : int | None
    images   : list[Path]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="pdf helper for images extraction")
    subparsers = parser.add_subparsers(dest='command', required=True)

    subparser = subparsers.add_parser('extract', aliases=['e'])
    subparser.add_argument('pdf', type=Path, help="pdf to extract images from")
    subparser.add_argument('page_num', type=int, help="page number of page to extract")

    subparser = subparsers.add_parser('extract-all', aliases=['a'])
    subparser.add_argument('pdf', type=Path, help="pdf to extract images from")

    subparser = subparsers.add_parser('strip', aliases=['s'])
    subparser.add_argument('pdf', type=Path, help="pdf to delete images from")
    subparser.add_argument('page_num', type=int, help="page number of page to strip images")
    subparser.add_argument('dpi', type=int, nargs='?', help="output DPI")

    subparser = subparsers.add_parser('strip-bg', aliases=['g'])
    subparser.add_argument('pdf', type=Path, help="pdf to delete background from")
    subparser.add_argument('page_num', type=int, help="page number of page to strip background")
    subparser.add_argument('num_fills', type=int, nargs='?', default=1, help="number of fills to strip")
    subparser.add_argument('dpi', type=int, nargs='?', help="output DPI")

    subparser = subparsers.add_parser('strip-both', aliases=['b'])
    subparser.add_argument('pdf', type=Path, help="pdf to delete both images and background from")
    subparser.add_argument('page_num', type=int, help="page number of page to strip")
    subparser.add_argument('num_fills', type=int, nargs='?', default=1, help="number of fills to strip")
    subparser.add_argument('dpi', type=int, nargs='?', help="output DPI")

    subparser = subparsers.add_parser('annotate', aliases=['t'])
    subparser.add_argument('pdf', type=Path, help="pdf to annotate images from")
    subparser.add_argument('page_num', type=int, help="page number of page to annotate")
    subparser.add_argument('dpi', type=int, nargs='?', help="output DPI")

    subparser = subparsers.add_parser('make-pdf', aliases=['m'])
    subparser.add_argument('dpi', type=int, help="images DPI")
    subparser.add_argument('images', type=Path, nargs='+', help="images named '[<prefix>-]<num>.<ext>'")

    args = parser.parse_args(namespace=Args())

    if args.command in ['make-pdf', 'm']:
        for img in args.images:
            if not img.is_file():
                parser.error(f"not a file: {img.as_posix()}")
        assert args.dpi is not None
        for pdf, pages in group_page_images(args.images).items():
            make_pdf(pages, pdf, args.dpi)
        parser.exit()

    if not args.pdf.is_file():
        parser.error(f"not a file: {args.pdf.as_posix()}")

    doc = fitz.open(args.pdf)

    if args.command in ['extract-all', 'a']:
        out_dir = args.pdf.with_name(f'{args.pdf.name}_all_pages')
        extract_all_images(doc, out_dir)

    elif args.command in ['extract', 'e']:
        out_dir = args.pdf.with_name(f'{args.pdf.name}_page{args.page_num}')
        extract_page_images(doc, args.page_num, out_dir)

    elif args.command in ['strip', 's']:
        out_img = args.pdf.with_name(f'{args.pdf.name}_page{args.page_num}_no_images.png')
        strip_page_images(doc, args.page_num, out_img, args.dpi)

    elif args.command in ['strip-bg', 'g']:
        out_img = args.pdf.with_name(f'{args.pdf.name}_page{args.page_num}_no_bg.png')
        strip_page(doc, args.page_num, args.num_fills, False, out_img, args.dpi)

    elif args.command in ['strip-both', 'b']:
        out_img = args.pdf.with_name(f'{args.pdf.name}_page{args.page_num}_no_both.png')
        strip_page(doc, args.page_num, args.num_fills, True, out_img, args.dpi)

    elif args.command in ['annotate', 't']:
        out_img = args.pdf.with_name(f'{args.pdf.name}_page{args.page_num}_annotated.png')
        render_annotated(doc, args.page_num, out_img, args.dpi)
