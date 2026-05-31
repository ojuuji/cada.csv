#! /bin/env python3

import argparse
import os
from pathlib import Path
from PIL import Image, ImageDraw
import re
import shutil
import subprocess
import sys
import tempfile

# waifu2x spec:  <rule>;...
# where <rule> spec: <noise_level>[:<img>[:x0,y0,x1,y1[,..]]]
# where 2 points means rectangle, 2+ - polygon
Waifu2xSpec = dict[Path, list[tuple[int, list[tuple[int, int]] | None]]]


def parse_waifu2x_spec(src_files: list[Path], spec: str) -> Waifu2xSpec:
    parsed: Waifu2xSpec = {img: [] for img in src_files}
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

    for rules in parsed.values():
        i = 1
        while i < len(rules):
            if rules[i][1] is None:
                del rules[i - 1]
            else:
                i += 1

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


def apply_waifu2x_spec(src_files: list[Path], out_dir: Path, spec: str, notify):
    if spec == '0':
        out_dir.mkdir()
        for img in src_files:
            shutil.copy(img, out_dir / img.name)
    elif spec in ['1', '2', '3']:
        target_list = out_dir.with_suffix('.txt')
        target_list.write_text('\n'.join(img.as_posix() for img in src_files))

        subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', target_list, '-o', out_dir,
                        '--method', 'noise', '--style', 'art_scan', '--noise-level', spec])
        target_list.unlink()
    else:
        rules = parse_waifu2x_spec(src_files, spec)
        sources: dict[tuple[Path, int], Image.Image] = {}
        targets = {src: Image.open(src) for src in src_files}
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
            im.save(out_dir / f'{source_path.stem}.png')


def run_waifu2x_dir(in_files: list[Path], out_dir: Path, noise_level: int):
    file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, prefix='waifu2x_', encoding='utf-8')
    file.write('\n'.join(img.as_posix() for img in in_files))
    file.close()
    out_dir.mkdir()
    subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', file.name, '-o', out_dir,
                    '--method', 'noise', '--style', 'art_scan', '--noise-level', str(noise_level)])
    os.unlink(file.name)


def run_waifu2x(src: Path, dst: Path, noise_level: int):
    subprocess.run([sys.executable, '-m', 'waifu2x.cli', '-i', src, '-o', dst,
                    '--method', 'noise', '--style', 'art_scan', '--noise-level', str(noise_level)])


class Args(argparse.Namespace):
    source: Path
    levels: list[int] | None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="waifu2x helper: apply all three noise levels unless overridden")
    parser.add_argument('-1', dest='levels', action='append_const', help="apply noise_level=1", const=1)
    parser.add_argument('-2', dest='levels', action='append_const', help="apply noise_level=2", const=2)
    parser.add_argument('-3', dest='levels', action='append_const', help="apply noise_level=3", const=3)
    parser.add_argument('source', type=Path, help="image or the images directory to process")

    args = parser.parse_args(namespace=Args())
    noise_levels = args.levels or [1, 2, 3]

    if args.source.is_file():
        for noise_level in noise_levels:
            print(f":: processing file {args.source.name} (noise_level={noise_level})")

            target = args.source.with_name(f'{args.source.stem}_noise{noise_level}.png')
            run_waifu2x(args.source, target, noise_level)

    elif args.source.is_dir():
        in_files = list(args.source.glob('*.*'))

        for noise_level in noise_levels:
            print(f":: processing dir {args.source.name} (noise_level={noise_level})")

            target = args.source.with_name(f'{args.source.name}_noise{noise_level}')
            run_waifu2x_dir(in_files, target, noise_level)

            for img in target.glob('*.*'):
                img.rename(args.source / f'{img.stem}_noise{noise_level}.png')
            target.rmdir()
    else:
        raise ValueError(f"path '{args.source.as_posix()}' does not exist")

    print(":: done")
