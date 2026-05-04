#! /bin/env python3

import argparse
from pathlib import Path

from common import strip_images


class Args(argparse.Namespace):
    dirs   : list[Path]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="strip images")
    parser.add_argument('dirs', type=Path, nargs='+', metavar='dir', help="dir with images")
    args = parser.parse_args(namespace=Args())

    print(":: stripping...")
    strip_images(args.dirs)
    print(":: done")
