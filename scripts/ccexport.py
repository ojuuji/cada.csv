#! /bin/env python3

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import partial
import os
from pathlib import Path
from PIL import Image
import shutil
import sqlite3

from common import strip_images

ROOT = Path(__file__).parent.parent


def export_csv(name: str, conn: sqlite3.Connection):
    print(f":: generating {name}.csv ...")
    cursor = conn.execute(f'select * from {name}_csv')
    with open(ROOT.joinpath(f'build/{name}.csv'), 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow([d[0] for d in cursor.description])
        writer.writerows(cursor)


def export_jekyll(name: str, conn: sqlite3.Connection):
    print(f":: generating Jekyll _data/{name}.json ...")
    data = conn.execute(f'select * from {name}_json').fetchone()[0]
    ROOT.joinpath(f'site/_data/{name}.json').write_text(data, encoding='utf-8')


def do_aliases(conn: sqlite3.Connection):
    export_csv('aliases', conn)


def do_all(conn: sqlite3.Connection):
    do_sets(conn)
    do_inventories(conn)
    do_aliases(conn)
    do_pieces(conn)
    do_jekyll_all(conn)


def do_inventories(conn: sqlite3.Connection):
    export_csv('inventories', conn)


def do_jekyll_all(conn: sqlite3.Connection):
    do_jekyll_sets(conn)
    do_jekyll_pieces(conn)
    do_jekyll_parts(conn)
    do_jekyll_meta(conn)


def do_jekyll_parts(conn: sqlite3.Connection):
    export_jekyll('parts', conn)


def do_jekyll_pieces(conn: sqlite3.Connection):
    export_jekyll('pieces', conn)


def do_jekyll_sets(conn: sqlite3.Connection):
    export_jekyll('sets', conn)


def do_jekyll_meta(conn: sqlite3.Connection):
    export_jekyll('meta', conn)


def do_pieces(conn: sqlite3.Connection):
    export_csv('pieces', conn)


def resize_image(src: Path, dst_dir: Path, size: tuple[int, int]):
    with Image.open(src) as img:
        img.thumbnail(size, Image.Resampling.LANCZOS)
        result = Image.new('RGBA', size, (0, 0, 0, 0))
        offset = ((size[0] - img.width) // 2, (size[1] - img.height) // 2)
        result.paste(img, offset)
        result.save(dst_dir / src.name)


def do_piece_images(conn: sqlite3.Connection):
    print(":: preparing to collect piece images ...")

    prev = ROOT / 'build' / 'pieces-prev'
    if prev.exists():
        prev.rename(prev.with_suffix('.prev'))
        shutil.rmtree(prev.with_suffix('.prev'))
    next = ROOT / 'build' / 'pieces'
    if next.exists():
        next.rename(prev)
    next.mkdir()

    print(":: collecting original piece images ...")
    cursor = conn.execute("""
select 'sets/' || set_num || '/' || version || '/pieces/' || img
     , 'build/pieces/' || piece_num || '.png'
  from pieces
 where img is not null
""")

    while row := cursor.fetchone():
        shutil.copy2(ROOT.joinpath(row[0]), ROOT.joinpath(row[1]))

    print(":: resizing ...")
    preview_size = conn.execute("select pv_width, pv_height from config").fetchone()

    resized = next / f'{preview_size[0]}x{preview_size[1]}'
    resized.mkdir()

    with ThreadPoolExecutor() as executor:
        executor.map(partial(resize_image, dst_dir=resized, size=preview_size), next.glob('*.png'))
    # for src in next.glob('*.png'):
    #     resize_image(src, resized)

    print(":: stripping ...")
    strip_images([resized])

    print(":: updating timestamps ...")
    for img in next.glob('*.png'):
        stat = os.stat(img)
        os.utime(resized / img.name, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def do_sets(conn: sqlite3.Connection):
    export_csv('sets', conn)


class Args(argparse.Namespace):
    commands: list[str]
    verbose : bool = False


COMMANDS = {
    'sets'         : "export sets.csv",
    'inventories'  : "export inventories.csv",
    'aliases'      : "export aliases.csv",
    'pieces'       : "export pieces.csv",
    'jekyll-sets'  : "export Jekyll _data/sets.json",
    'jekyll-pieces': "export Jekyll _data/pieces.json",
    'jekyll-parts' : "export Jekyll _data/parts.json",
    'jekyll-meta'  : "export Jekyll _data/meta.json",
    'all'          : "export all the above",
    'jekyll-all'   : "export all Jekyll _data files",
    'piece-images' : "collect piece images",
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='commands:\n' + '\n'.join(f'  {k:<16} {v}' for k, v in COMMANDS.items())
    )
    parser.add_argument('-v', '--verbose', action='store_true', help="print additional info")
    parser.add_argument('commands', metavar='command', nargs='+', choices=COMMANDS.keys())
    args = parser.parse_args(namespace=Args())

    conn = sqlite3.connect(ROOT / 'build/index.db')

    for command in args.commands:
        func_name = f'do_{command.replace('-', '_')}'
        globals()[func_name](conn)

    print(":: done")
