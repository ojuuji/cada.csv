#! /bin/env python3

import argparse
from pathlib import Path
from PIL import Image
import re

from common import Config, read_ini

AVG_SIZE_KEY = 'pieces_extracted_avg_size'


def update_avg_size(ini: Path, config: Config):
    dirs = [ini.parent / f'pieces-extracted-{s}' for s in ['merged-edited', 'merged', 'original-edited', 'original']]
    pieces_dir = next((d for d in dirs if d.exists()), None)
    if pieces_dir is None:
        return

    w_sum = 0
    h_sum = 0
    count = 0
    for img in pieces_dir.glob('*.png'):
        w, h = Image.open(img).size
        w_sum = w_sum + w
        h_sum = h_sum + h
        count = count + 1

    config[AVG_SIZE_KEY] = f'{w_sum // count}x{h_sum // count}'
    short_name = str(pieces_dir.relative_to(pieces_dir.parents[2]))
    print(f":: calculated avg. size for {short_name:41}: {config[AVG_SIZE_KEY]}")

    lines = [line for line in ini.read_text(encoding='utf-8').splitlines() if not line.startswith(f'{AVG_SIZE_KEY}=')]
    lines.append(f'{AVG_SIZE_KEY}={config[AVG_SIZE_KEY]}')
    data = '\n'.join(sorted(lines, key=lambda s: s.split('=')[0].casefold())) + '\n'
    ini.write_text(data, newline='\n', encoding='utf-8')


class Args(argparse.Namespace):
    command: str
    reindex: bool = False
    count  : int = 5


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="list sets with the largest not yet extracted images", add_help=False)
    parser.add_argument('-r', '--reindex', action='store_true', help=f"reset {AVG_SIZE_KEY}")
    parser.add_argument('-c', '--count', type=int, default=5, help="number of sets to list")
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('list', aliases=['l'])
    args = parser.parse_args(namespace=Args())

    all: dict[tuple[int, int], str] = {}

    for ini in Path(__file__).parent.parent.glob('sets/C*/*/info.ini'):
        config = read_ini(ini)
        if config.get('pieces_extracted', '1') in ['0', 'n/a']:
            continue
        if AVG_SIZE_KEY not in config or args.reindex:
            update_avg_size(ini, config)
            if AVG_SIZE_KEY not in config:
                continue
        if config.get('pieces_extracted', '0') == '1':
            continue

        if match := re.fullmatch(r'(\d+)x(\d+)', config[AVG_SIZE_KEY]):
            all[(int(match[1]), int(match[2]))] = f'{ini.parent.parent.name}/{ini.parent.name}'
        else:
            raise ValueError(f"invalid {AVG_SIZE_KEY} value: {repr(config[AVG_SIZE_KEY])}")

    keys = sorted(all.keys(), reverse=True)[:args.count]
    for key in keys:
        print(f' {key[0]:>3}x{key[1]:<3} {all[key]}')
