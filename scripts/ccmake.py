#! /bin/env python3

import argparse
import csv
from itertools import islice
from pathlib import Path
from pydantic import BaseModel, Field, field_validator, model_validator
import re
import sqlite3
import sys
from typing import Any
import yaml

from common import canonicalize_piece_num, Piece, read_ini

CDN_URL = "https://cdn.cadacsv.com"
PREVIEW_SIZE = (85, 85)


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
            if 'quality' not in data:
                data['quality'] = 'digital'
            elif data['quality'] != 'digital:bad':
                raise ValueError("field 'quality' must be omitted for N{16}.pdf files")
        elif data.get('from', '') == 'gdrive:official':
            if 'quality' not in data:
                data['quality'] = 'digital'
            elif data['quality'] != 'digital:bad':
                raise ValueError("field 'quality' must be omitted for gdrive:official files")
        return data

    @field_validator('quality')
    @classmethod
    def verify_quality(cls, value: Any):
        if value not in ['digital', 'digital:bad', 'photo', 'scan', 'screenshot']:
            raise ValueError(f"invalid 'quality' field value: {repr(value)}")
        return value


class SetVersionModel(IniModel):
    num_pieces: int | None = Field(None, alias='total_bom')
    bom_ref   : str | None = None
    bom_file  : str | None = None
    notes     : list[str] = []
    has_w     : bool | None = Field(None, alias='w_on_front_page')
    refs      : list[RefModel]

    @model_validator(mode='before')
    @classmethod
    def preprocess_set_version(cls, data: dict[str, Any]) -> dict:
        refs = {}
        filtered = {}
        globals = {}
        ignored_keys = {'bom_clip', 'bom_dpi_forced', 'bom_force_export', 'bom_waifu2x', 'pieces_exported',
                        'pieces_extracted', 'pieces_extracted_avg_size', 'skip_5_30_diff', 'total_bom_verified',
                        'tried_to_vv', 'version_verified', 'voice_verified'}

        for key, value in data.items():
            if key.endswith('.pdf'):
                refs.setdefault(key, {})['spec'] = value
            elif '.pdf_' in key:
                idx = key.find('.pdf_')
                refs_key = key[idx + 5:]
                if refs_key == 'SKU':
                    refs_key = 'sku'
                refs.setdefault(key[:idx + 4], {})[refs_key] = value
            elif key == 'from' or key == 'quality':
                globals[key] = value
            elif key == 'bom':
                filtered['bom_ref'] = re.sub(r'(\.pdf)(\[[^]]+\])', r'\2\1', value)
                filtered['bom_file'] = value.split('[')[0]
            elif key not in ignored_keys and not key.startswith('image'):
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
        data = SetVersionModel.model_validate(read_ini(ini)).model_dump()
    except Exception as e:
        raise ValueError(f"failed to import set version {set_num}/{version}") from e

    conn.execute("insert into set_versions values (:set_num, :version, :num_pieces, :bom_ref, :bom_file, :has_w)",
                 {'set_num': set_num, 'version': version, **data})
    conn.executemany("insert into set_version_notes values (:set_num, :version, :note)",
                     [{'set_num': set_num, 'version': version, 'note': note} for note in data['notes']])
    conn.executemany("insert into set_version_refs values (:set_num, :version, :file, :quality, :spec, :from_, :sku)",
                     [{'set_num': set_num, 'version': version, **ref} for ref in data['refs']])

    path = ini.parent / 'bom.csv'
    if path.exists():
        conn.executemany("insert into bom values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         [[set_num, version, *row] for row in read_csv(path)])

    def image_priority(row):
        path = Path(row[0])
        priorities = ["render", "model", "cover"]
        for i, prefix in enumerate(priorities):
            if path.stem == prefix:
                return i * 100
            if path.stem.startswith(prefix):
                return i + int(path.stem.removeprefix(prefix))
        return len(priorities) * 100

    path = ini.parent / 'images.csv'
    if path.exists():
        images = sorted([[set_num, version, image_priority(row), *row] for row in read_csv(path)], key=lambda x: x[2])  # type: ignore
        conn.executemany("insert into set_images values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", images)

    path = ini.parent / 'pieces.csv'
    if path.exists():
        conn.executemany("insert into piece_images values (?, ?, ?, ?, ?, ?, ?, ?)",
                         [[set_num, version, row[0].removesuffix('.png'), *row] for row in read_csv(path)])  # type: ignore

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
        set = SetModel.model_validate(read_ini(ini))
    except Exception as e:
        raise ValueError(f"failed to import set {set_num}") from e

    conn.execute("insert into sets values (?, ?, ?)", (set_num, set.title, set.num_pieces))
    conn.executemany("insert into set_notes values (?, ?)", [(set_num, note) for note in set.notes])
    for version_ini in ini.parent.glob('*/info.ini'):
        import_set_version(version_ini, conn)


def build_aliases(conn: sqlite3.Connection):
    sql_pieces = """
select set_num, version, piece_num
  from inventories
 group by piece_num
"""
    for set_num, version, piece_num in conn.execute(sql_pieces).fetchall():
        canonical = canonicalize_piece_num(Piece(piece_num, set_num, version))
        # Insert even if piece_num == alias. See details in the aliases table
        # declaration in schema.sql
        conn.execute("insert into aliases (piece_num, alias) values (?, ?)", (canonical, piece_num))


PART_NUM_PATTERNS = [
    r'(20\dR)?(?P<part_num>D[A-Z]\d{4})\d{4}',
    r'(20\dR|2050)?(?P<part_num>J[A-Z]\d{4})(\d{4}(\.ERR\d?)?)?',
    r'20\dR\w{10}',
    r'304\d{3}R\d{10}',
    r'4\d{2}AR\w{10}',
    'RC710080001',
    r'03\.99\.00GS12\.03',
    r'03\.99\.00M82\.01',
    r'01\.04\.04\.0055',
    r'05\.02\.0JM3048\.01',
    r'05\.02\.0JM9065\.01',
    r'06\.10\.01\.0000\d{2}',
    r'06\.02\.00C\d{5}\.\d{2}',
]


def extract_part_num(piece_num: str):
    for pattern in PART_NUM_PATTERNS:
        if match := re.fullmatch(pattern, piece_num):
            return match.groupdict().get('part_num')
    raise ValueError(f"failed to extract part_num from {piece_num}")


def build_piece_props(conn: sqlite3.Connection):
    sql_canonical_pieces = """
select piece_num
  from canonical_inventories
 group by piece_num
"""
    for piece_num, in conn.execute(sql_canonical_pieces).fetchall():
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


def db(limit: int | None):
    print(":: building db ...")

    root = Path(__file__).joinpath('../../').resolve()
    db = root.joinpath('build/index.db')
    db.unlink(missing_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript(root.joinpath('scripts/schema.sql').read_text())
    conn.execute("insert into config values (?, ?, ?)", (CDN_URL, PREVIEW_SIZE[0], PREVIEW_SIZE[1]))

    mandatory_set_nums = ['C51009', 'C61041', 'C66010', 'C71008', 'C81011']
    mandatory = set() if limit is None else {root / f'sets/{s}/info.ini' for s in mandatory_set_nums}
    for ini in islice(root.glob('sets/C*/info.ini'), limit):
        import_set(ini, conn)
        mandatory.discard(ini)
    for ini in mandatory:  # referenced in docs, would fail the site build if missing
        import_set(ini, conn)

    build_aliases(conn)
    build_piece_props(conn)

    for yml in root.glob('parts/*.yml'):
        import_part(yml, conn)

    conn.commit()  # call once at the end for the best performance

    for row in conn.execute('select * from ts_dupes').fetchall():
        print(f"warning: duplicate image ts: {row}", file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="helper utility")
    subparser = parser.add_subparsers(dest='action', required=True).add_parser('db', help="build db")
    subparser.add_argument('--limit', type=int, default=None, help="limit number of sets to import")
    args = parser.parse_args()
    db(args.limit)

    print(":: done")
