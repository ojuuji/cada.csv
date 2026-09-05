import csv
from functools import cache
from pathlib import Path
from pytest_check import check
import re
from typing import Any

from common import read_ini

Set = Path
SetVersion = tuple[Path, dict[str, Any]]
SetInventory = tuple[Path, list[str]]


@cache
def find_sets() -> list[Set]:
    res = []
    for ini in Path(__file__).parent.parent.glob('sets/C*/info.ini'):
        res.append(ini.parent)
    return res


@cache
def find_set_versions() -> list[SetVersion]:
    res = []
    for ini in Path(__file__).parent.parent.glob('sets/C*/*/info.ini'):
        res.append((ini.parent, read_ini(ini)))
    return res


@cache
def find_set_inventories() -> list[SetInventory]:
    res = []
    for inventory in Path(__file__).parent.parent.glob('sets/C*/*/inventory.csv'):
        with inventory.open() as f:
            piece_nums = [row[1] for row in csv.reader(f)]
            res.append((inventory.parent, piece_nums))
    return res


def pytest_generate_tests(metafunc):
    if 'set' in metafunc.fixturenames:
        sets = find_sets()
        metafunc.parametrize('set', sets, ids=[f'{d.name}' for d in sets])
    if 'set_ver' in metafunc.fixturenames:
        set_versions = find_set_versions()
        metafunc.parametrize('set_ver', set_versions, ids=[f'{d.parent.name}/{d.name}' for d, _ in set_versions])
    if 'set_inv' in metafunc.fixturenames:
        set_inventories = find_set_inventories()
        metafunc.parametrize('set_inv', set_inventories, ids=[f'{d.parent.name}/{d.name}' for d, _ in set_inventories])


def test_set_configs_are_sorted(set: Set):
    ini = set / 'info.ini'
    actual = ini.read_text(encoding='utf-8')
    expected = '\n'.join(sorted(actual.splitlines(), key=lambda s: s.split('=')[0].casefold())) + '\n'
    assert actual == expected


def test_set_ver_configs_are_sorted(set_ver: SetVersion):
    path, _ = set_ver
    ini = path / 'info.ini'
    actual = ini.read_text(encoding='utf-8')
    expected = '\n'.join(sorted(actual.splitlines(), key=lambda s: s.split('=')[0].casefold())) + '\n'
    assert actual == expected


def test_uses_valid_sku_format(set_ver: SetVersion):
    path, config = set_ver
    set_num = path.parent.name
    for key, value in config.items():
        if key.endswith('_SKU'):
            assert re.fullmatch(fr'403AR{set_num}00[0-2]\d|06.03.00{set_num}.0[1-9]', value) is not None


def test_has_sku_if_verified(set_ver: SetVersion):
    config = set_ver[1]
    if config.get('version_verified', '') == '1':
        assert next((key for key in config.keys() if key.endswith('_SKU')), None) is not None


def test_no_sku_in_x(set_ver: SetVersion):
    path, config = set_ver
    if path.name.startswith('X'):
        assert next((key for key in config.keys() if key.endswith('_SKU')), None) is None


def test_contains_version_verified(set_ver: SetVersion):
    config = set_ver[1]
    assert 'version_verified' in config


def test_either_vv_or_tried(set_ver: SetVersion):
    config = set_ver[1]
    if 'tried_to_vv' in config:
        assert config['tried_to_vv'] == '1' and config.get('version_verified', '') == '0'
    else:
        assert config.get('version_verified', '') in ['1', '2', 'n/a']


def test_no_vv_mismatch(set_ver: SetVersion):
    path, config = set_ver
    vv = config.get('version_verified', '')
    if vv in ['1', '2']:
        assert re.fullmatch(r'\d+', path.name) is not None
    elif vv == '0':
        assert re.fullmatch(r'X\d+', path.name) is not None
    else:
        assert vv == 'n/a'


def test_pdf_spec_matches_dir(set_ver: SetVersion):
    path, config = set_ver
    actual = f'{path.parent.name}/{path.name}'
    for key, value in config.items():
        if key.endswith('.pdf'):
            assert value == actual or value.startswith(f'{actual}-')


def test_lists_all_pdf(set_ver: SetVersion):
    path, config = set_ver
    for pdf in path.glob('*.pdf'):
        assert pdf.name in config


def test_listed_pdf_exist(set_ver: SetVersion):
    path, config = set_ver
    for key in config.keys():
        if key.endswith('.pdf'):
            assert path.joinpath(key).exists()


def test_exported_pieces_are_in_inventory(set_inv: SetInventory):
    path, piece_nums = set_inv
    for img in path.glob('pieces-exported/*'):
        check.is_in(img.stem, piece_nums)


def test_extracted_pieces_are_in_inventory(set_inv: SetInventory):
    path, piece_nums = set_inv
    for img in path.glob('pieces-extracted/*'):
        check.is_in(img.stem, piece_nums)


def test_joined_pieces_match_inventory(set_inv: SetInventory):
    path, piece_nums = set_inv
    pieces = path / 'pieces.csv'
    if pieces.exists():
        with pieces.open() as f:
            piece_nums_joined = [row[0].removesuffix('.png') for row in csv.reader(f)]
        assert sorted(piece_nums) == sorted(piece_nums_joined)
