#! /bin/env python3

import argparse
from datetime import datetime
import os
from pathlib import Path


def pretty_date(path: Path):
    st = path.stat()
    dt = datetime.fromtimestamp(st.st_mtime)
    return f"{dt.strftime('%d-%h-%Y %H:%M:%S')}.{st.st_mtime_ns % 10_000_000:07d}"


parser = argparse.ArgumentParser()
parser.add_argument('files', metavar='file', nargs='+', type=Path)
args = parser.parse_args()

for path in args.files:
    print(f":: {path}")
    print(f"was: {pretty_date(path)}")
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 100))
    print(f"now: {pretty_date(path)}")
