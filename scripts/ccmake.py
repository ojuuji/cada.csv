#! /bin/env python

import argparse
from configparser import ConfigParser
import json
import os
from pathlib import Path
import subprocess
import sys
from pydantic import BaseModel, Field, RootModel, model_validator
import sqlite3
from typing import Optional
import yaml
from PIL import Image
import imagesize
import csv
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from .inject_ts import encode_ts


def index(dir: Path):
    # set_num, version = dir.parent.name, dir.name
    # print(f":: indexing {set_num}/{version} ...")

    for glob in ['bom/p*', 'pieces-exported/*.png', 'pieces-extracted/*.png']:
        rows = []
        for img in dir.glob(glob):
            with Image.open(img) as i:
                width, height = i.size
            ts_encoded = encode_ts(os.stat(img).st_mtime_ns // 100)
            rows.append([img.name, width, height, ts_encoded])

        if rows:
            with dir.joinpath(glob).parent.with_suffix('.csv').open('w', newline='') as file:
                writer = csv.writer(file, lineterminator='\n')
                writer.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="index images", add_help=False)
    parser.add_argument('go', help="start operation")
    args = parser.parse_args()
    if args.go != 'go':
        parser.error("invalid argument")

    paths = list(Path(__file__).parent.parent.glob('sets/C*/*/'))
    chunksize = max(1, len(paths) // ((os.cpu_count() or 4) * 4))

    with ProcessPoolExecutor() as executor:
        executor.map(index, paths, chunksize=chunksize)
    # for path in paths:
    #     index(path)

    print(":: done")
