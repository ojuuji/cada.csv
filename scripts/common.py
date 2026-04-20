from configparser import ConfigParser
from pathlib import Path


def read_ini(ini: Path) -> dict:
    config = ConfigParser(interpolation=None)
    config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')

    return dict(config['root'])
