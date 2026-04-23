from configparser import ConfigParser
from pathlib import Path
from typing import Any


Config = dict[str, Any]


def read_ini(ini: Path) -> Config:
    config = ConfigParser(interpolation=None)
    config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')

    return dict(config['root'])
