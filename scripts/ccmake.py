#! /bin/env python

import argparse
from concurrent.futures import ProcessPoolExecutor
from configparser import ConfigParser
import csv
import os
from pathlib import Path
from PIL import Image
from pydantic import BaseModel, Field, field_validator, model_validator
import re
import sqlite3
import string
import sys
from typing import Any
import yaml

from txt_to_csv import Piece, canonicalize_piece_num


def index_set_version(dir: Path):
    # set_num, version = dir.parent.name, dir.name
    # print(f":: indexing {set_num}/{version} ...")

    for glob in ['bom/p*', 'pieces-exported/*.png', 'pieces-extracted/*.png']:
        rows = []
        for img in dir.glob(glob):
            with Image.open(img) as i:
                width, height = i.size
            ts = os.stat(img).st_mtime_ns // 100
            rows.append([img.name, width, height, ts])

        if rows:
            csv_path = dir.joinpath(glob.replace('-', '_')).parent.with_suffix('.csv')
            with csv_path.open('w', newline='') as file:
                writer = csv.writer(file, lineterminator='\n')
                writer.writerows(rows)


def index():
    print(":: indexing images ...")

    dirs = list(Path(__file__).parent.parent.glob('sets/C*/*/'))
    chunksize = max(1, len(dirs) // ((os.cpu_count() or 4) * 4))

    with ProcessPoolExecutor() as executor:
        executor.map(index_set_version, dirs, chunksize=chunksize)
    # for dir in dirs:
    #     index_set_version(dir)


class IniModel(BaseModel):
    model_config = {'extra': 'forbid'}

    @model_validator(mode='before')
    @classmethod
    def preprocess_notes(cls, data: dict) -> dict:
        notes = [data.pop('note')] if 'note' in data else []
        while note := data.pop(f'note{len(notes) + 1}', None):
            notes.append(note)
        if notes:
            data['notes'] = notes

        return data


class RefModel(IniModel):
    file   : str
    quality: str
    spec   : str | None = None
    from_  : str = Field(alias='from')
    sku    : str | None = None

    @model_validator(mode='before')
    @classmethod
    def add_defaults(cls, data: dict[str, Any]) -> dict:
        if re.match(r'\d{16}\.pdf', data.get('file', '')):
            if 'from' in data:
                raise ValueError("field 'from' must be omitted for N{16}.pdf files")
            data['from'] = 'cn.doubleeagle-group.com'
            if 'quality' in data:
                raise ValueError("field 'quality' must be omitted for N{16}.pdf files")
            data['quality'] = 'digital'
        elif data.get('from', '') == 'gdrive:official':
            if 'quality' in data:
                raise ValueError("field 'quality' must be omitted for gdrive:official files")
            data['quality'] = 'digital'
        return data

    @field_validator('quality')
    @classmethod
    def verify_quality(cls, value: Any):
        if value not in ['digital', 'photo', 'scan']:
            raise ValueError(f"invalid 'quality' field value: {repr(value)}")
        return value



class SetVersionModel(IniModel):
    num_pieces: int | None = Field(None, alias='total_bom')
    bom       : str | None = None
    notes     : list[str] = []
    has_w     : bool | None = Field(None, alias='w_on_front_page')
    refs      : list[RefModel]

    @model_validator(mode='before')
    @classmethod
    def preprocess_set_version(cls, data: dict[str, Any]) -> dict:
        refs = {}
        filtered = {}
        globals = {}
        ignored_keys = {'bom_dpi_forced', 'bom_force_export', 'bom_num_pages_override', 'pieces_exported',
                        'pieces_extracted', 'pieces_extracted_avg_size', 'resize_mask_when_merging',
                        'total_bom_verified', 'tried_to_vv', 'version_verified', 'voice_verified'}

        for key, value in data.items():
            if key.endswith('.pdf'):
                refs.setdefault(key, {})['spec'] = value
            elif '.pdf_' in key:
                idx = key.find('.pdf_')
                refs.setdefault(key[:idx + 4], {})[key[idx + 5:]] = value
            elif key == 'from' or key == 'quality':
                globals[key] = value
            elif key not in ignored_keys:
                filtered[key] = value

        filtered['refs'] = [{'file': key, **globals, **value} for key, value in refs.items()]

        return filtered


def read_csv(path: Path):
    with path.open(newline='', encoding='utf-8') as f:
        reader = csv.reader(f)
        return [[None if cell == '' else cell for cell in row] for row in reader]


def import_set_version(ini: Path, conn: sqlite3.Connection):
    set_num, version = ini.parent.parent.name, ini.parent.name
    try:
        config = ConfigParser(interpolation=None)
        config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')
        data = SetVersionModel.model_validate(dict(config['root'])).model_dump()
    except Exception as e:
        raise ValueError(f"failed to import set version {set_num}/{version}") from e

    conn.execute("insert into set_versions values (:set_num, :version, :num_pieces, :bom, :has_w)",
                 {'set_num': set_num, 'version': version, **data})
    conn.executemany("insert into set_version_notes values (:set_num, :version, :note)",
                     [{'set_num': set_num, 'version': version, 'note': note} for note in data['notes']])
    conn.executemany("insert into set_version_refs values (:set_num, :version, :file, :quality, :spec, :from_, :sku)",
                     [{'set_num': set_num, 'version': version, **ref} for ref in data['refs']])

    for table in ['bom', 'pieces_exported', 'pieces_extracted']:
        path = ini.parent / f'{table}.csv'
        if path.exists():
            conn.executemany(f"insert into {table} values (?, ?, ?, ?, ?, ?)",
                             [[set_num, version, *row] for row in read_csv(path)])

    path = ini.parent / 'inventory.csv'
    if path.exists():
        conn.executemany("insert into inventories values (?, ?, ?, ?)",
                         [[set_num, version, row[1], row[0]] for row in read_csv(path)])


class SetModel(IniModel):
    title     : str | None = None
    num_pieces: int | None = Field(None, alias='total_box')
    notes     : list[str] = []

    @field_validator('num_pieces', mode='before')
    @classmethod
    def validate_num_pieces(cls, v):
        return None if v == 'n/a' else v


def import_set(ini: Path, conn: sqlite3.Connection):
    set_num = ini.parent.name
    try:
        config = ConfigParser(interpolation=None)
        config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')
        set = SetModel.model_validate(dict(config['root']))
    except Exception as e:
        raise ValueError(f"failed to import set {set_num}") from e

    conn.execute("insert into sets values (?, ?, ?)", (set_num, set.title, set.num_pieces))
    conn.executemany("insert into set_notes values (?, ?)", [(set_num, note) for note in set.notes])
    for version_ini in ini.parent.glob('*/info.ini'):
        import_set_version(version_ini, conn)


def build_aliases(conn: sqlite3.Connection):
    SQL_PIECES = """
select set_num, version, piece_num
  from inventories
 group by piece_num
"""
    for set_num, version, piece_num in conn.execute(SQL_PIECES).fetchall():
        canonical = canonicalize_piece_num(Piece(piece_num, set_num, version))
        # Insert even if piece_num == alias. See details in the aliases table
        # declaration in schema.sql
        conn.execute("insert into aliases (piece_num, alias) values (?, ?)", (canonical, piece_num))


PART_NUM_PATTERNS = [
    r'(20\dR)?(?P<part_num>D[A-Z]\d{4})\d{4}',
    r'(20\dR|2050)?(?P<part_num>J[A-Z]\d{4})(\d{4}(\.ERR)?)?',
    r'20\dR\w{10}',
    r'304\d{3}R\d{10}',
    r'4\d{2}AR\w{10}',
    'RC710080001',
]


def extract_part_num(piece_num: str):
    for pattern in PART_NUM_PATTERNS:
        if match := re.fullmatch(pattern, piece_num):
            return match.groupdict().get('part_num')
    raise ValueError(f"failed to extract part_num from {piece_num}")


def build_piece_props(conn: sqlite3.Connection):
    SQL_CANONICAL_PIECES = """
select piece_num
  from canonical_inventories
 group by piece_num
"""
    for piece_num, in conn.execute(SQL_CANONICAL_PIECES).fetchall():
        if part_num := extract_part_num(piece_num):
            conn.execute("insert into piece_props (piece_num, part_num) values (?, ?)", (piece_num, part_num))


def import_part(yml: Path, conn: sqlite3.Connection):
    part_num = yml.stem
    data = yaml.safe_load(yml.read_text())
    if 'name' in data:
        conn.execute("insert into part_props (part_num, name) values (?, ?)", (part_num, data['name']))
    for piece in data.get('pieces', []):
        for piece_num, name in piece.items():
            conn.execute("update piece_props set name = ? where piece_num = ?", (name, piece_num))


def db():
    print(":: building db ...")

    root = Path(__file__).joinpath('../../').resolve()
    db = root.joinpath('build/index.db')
    db.unlink(missing_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript(root.joinpath('scripts/schema.sql').read_text())

    for ini in root.glob('sets/C*/info.ini'):
        import_set(ini, conn)

    build_aliases(conn)
    build_piece_props(conn)

    for yml in root.glob('parts/*.yml'):
        import_part(yml, conn)

    conn.commit()  # call once at the end for the best performance

    for row in conn.execute('select * from ts_dupes').fetchall():
        print(f"warning: duplicate image ts: {row}", file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="helper utility", add_help=False)
    parser.add_argument('target', metavar='index|db', help="what to do: index images or build db")
    args = parser.parse_args()
    if args.target == 'index':
        index()
    elif args.target == 'db':
        db()
    else:
        parser.error("invalid argument")

    print(":: done")
