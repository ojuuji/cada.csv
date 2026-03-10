#! /bin/env python

import argparse
from configparser import ConfigParser
import json
from pathlib import Path
import subprocess
from pydantic import BaseModel, Field, RootModel, model_validator
import sqlite3
from typing import Optional
import yaml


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
    file : str
    spec : Optional[str] = None
    from_: Optional[str] = Field(None, alias='from')
    sku  : Optional[str] = None


class InventoryItemModel(IniModel):
    piece_num: str
    quantity : int


class ImgModel(RootModel):
    root: dict[str, list[int]]


class SetVersionModel(IniModel):
    version         : str
    total_bom       : Optional[int] = None
    bom             : Optional[str] = None
    bom_pages       : Optional[list[ImgModel]] = None
    notes           : list[str] = None
    w_on_front_page : Optional[bool] = None
    refs            : list[RefModel]
    inventory       : list[InventoryItemModel]
    pieces_exported : Optional[list[ImgModel]] = None
    pieces_extracted: Optional[list[ImgModel]] = None

    @model_validator(mode='before')
    @classmethod
    def preprocess_set_version(cls, data: dict) -> dict:
        refs = {}
        filtered = {}
        global_from = {}
        ignored_keys = {'bom_dpi_forced', 'bom_force_export', 'bom_num_pages_override',
                        'pieces_extracted_avg_size', 'resize_mask_when_merging',
                        'total_bom_verified', 'tried_to_vv', 'version_verified', 'voice_verified'}

        for key, value in data.items():
            if key.endswith('.pdf'):
                refs.setdefault(key, {})['spec'] = value
            elif '.pdf_' in key:
                idx = key.find('.pdf_')
                refs.setdefault(key[:idx + 4], {})[key[idx + 5:]] = value
            elif key == 'from':
                global_from = {'from': value}
            elif key not in ignored_keys:
                filtered[key] = value

        filtered['refs'] = [{'file': key, **global_from, **value} for key, value in refs.items()]

        return filtered


class SetModel(IniModel):
    set_num  : str
    set_title: str = None
    notes    : list[str] = None
    total_box: Optional[int] = None
    versions : list[SetVersionModel]

    @model_validator(mode='before')
    @classmethod
    def preprocess_set(cls, data: dict) -> dict:
        data = {'set_title' if k == 'title' else k: v for k, v in data.items()}
        return {k: None if k == 'total_box' and v == 'n/a' else v for k, v in data.items()}


SQL_INVENTORY = """
select piece_num, quantity
  from inventories
 where set_num = ?
   and version = ?
 order by piece_num
"""


SQL_IMG = """
select img, width, height
  from %s
 where set_num = ?
   and version = ?
 order by img
"""


def read_set_version(ini: Path, db: sqlite3.Connection) -> SetVersionModel:
    print(f":: reading {ini} ...")

    set_num, version = ini.parent.parent.name, ini.parent.name
    config = ConfigParser(interpolation=None)
    config.read_string(f'[root]\nversion={version}\n{ini.read_text()}')
    data = dict(config['root'])

    db.row_factory = sqlite3.Row

    inventory = db.execute(SQL_INVENTORY, (set_num, version)).fetchall()
    data['inventory'] = [dict(item) for item in inventory]

    db.row_factory = lambda cursor, row: {row[0]: [row[1], row[2]]}

    data.pop('pieces_exported', None)
    if pieces := db.execute(SQL_IMG % 'pieces_exported', (set_num, version)).fetchall():
        data['pieces_exported'] = [piece for piece in pieces]

    data.pop('pieces_extracted', None)
    if pieces := db.execute(SQL_IMG % 'pieces_extracted', (set_num, version)).fetchall():
        data['pieces_extracted'] = [piece for piece in pieces]

    if pages := db.execute(SQL_IMG % 'bom', (set_num, version)).fetchall():
        data['bom_pages'] = [page for page in pages]

    return SetVersionModel.model_validate(data)


def read_set(ini: Path, db: sqlite3.Connection) -> SetModel:
    print(f":: reading {ini} ...")

    config = ConfigParser(interpolation=None)
    config.read_string(f'[root]\nset_num={ini.parent.name}\n{ini.read_text()}')

    data = dict(config['root'])
    data['versions'] = [read_set_version(ini, db) for ini in ini.parent.glob('*/info.ini')]

    return SetModel.model_validate(data)


def save_data(dst: Path, sets: list[SetModel]):
    def represent_int_list(dumper, data):
        if all(isinstance(i, int) for i in data):
            return dumper.represent_sequence('tag:yaml.org,2002:seq', data, flow_style=True)
        return dumper.represent_sequence('tag:yaml.org,2002:seq', data, flow_style=False)

    yaml.add_representer(list, represent_int_list)

    print(":: saving sets.yml ...")
    with dst.open('w') as f:
        yaml.dump([set.model_dump(by_alias=True) for set in sets], f, allow_unicode=True, sort_keys=False)


def generate_sets(db: sqlite3.Connection):
    ini_files = Path(__file__).parent.parent.glob('sets/C*/info.ini')
    sets = [read_set(ini, db) for ini in ini_files if '+' not in ini.parent.name]
    save_data(Path(__file__).parent.joinpath('../site/_data/sets.yml'), sets)


SQL_PIECES = """
select json_group_object(
           piece_num,
           json_object(
               'ts', ts,
               'sets', json(sets),
               'images', json(images)
           )
       )
  from pieces
  join (
        select piece_num
             , json_group_array(
                   json_object(
                       'set_num', set_num,
                       'version', version
                   )
               ) sets
          from inventories
         group by piece_num
       )
 using (piece_num)
  join (
        select piece_num
             , json_group_array(
                   json_object(
                       'set_num', set_num,
                       'version', version,
                       'img', img,
                       'type', type,
                       'width', width,
                       'height', height,
                       'ts', ts
                   )
               ) images
          from piece_images
         group by piece_num
       )
 using (piece_num)
"""


def generate_pieces(db: sqlite3.Connection):
    print(":: generating pieces.yml ...")

    row = db.execute(SQL_PIECES).fetchone()
    data = json.loads(row[0])

    with Path(__file__).parent.joinpath('../site/_data/pieces.yml').open('w') as f:
        yaml.dump(data, f, allow_unicode=True, sort_keys=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="prepare Jekyll site/_data", add_help=False)
    parser.add_argument('target', metavar='sets|pieces', help="generate sets.yml or pieces.yml")
    args = parser.parse_args()
    if args.target not in ['sets', 'pieces']:
        parser.error("invalid argument")

    db_path = Path(__file__).joinpath('../../build/index.db').resolve()
    if not db_path.exists():
        raise RuntimeError("index db does not exist")
    conn = sqlite3.connect(db_path)

    if args.target == 'sets':
        generate_sets(conn)
    else:
        generate_pieces(conn)

    print(":: done")
