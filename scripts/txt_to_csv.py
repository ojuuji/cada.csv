#! /bin/env python3

import argparse
from pathlib import Path
import re

from common import canonicalize_piece_num, Piece


def parse_csv(csv: Path) -> tuple[str, int, int]:
    lines = csv.read_text().splitlines()
    data = ''
    total, unique = 0, 0

    for line in lines:
        quantity, piece_num = line.split(',', 2)
        data += f'{quantity}x\n{piece_num}\n'
        unique += 1
        total += int(quantity)

    return data, total, unique


def parse_txt(txt: Path) -> tuple[str, int, int]:
    lines = txt.read_text().splitlines()
    if len(lines) % 2 != 0:
        raise ValueError("file has odd number of lines")

    xn_regex = None
    total, unique = 0, 0
    existing = {}
    csv_data = ''

    for i in range(1, len(lines), 2):
        xn, piece_num = lines[i - 1], lines[i]
        if xn_regex is None:
            for regex in [r'(\d+)x', r'x(\d+)', r'X(\d+)']:
                if re.fullmatch(regex, xn):
                    xn_regex = regex
                    break
            if xn_regex is None:
                raise ValueError(f"unexpected quantity line: {repr(xn)}")

        if not (match := re.fullmatch(xn_regex, xn)):
            raise ValueError(f"{txt.as_posix()}:{i} : expected '{xn_regex}' but found '{xn}'")
        quantity = int(match[1])
        total += quantity
        unique += 1

        exceptions = [
            r'01\.04\.04\.0055',
            r'03\.99\.00GS12.03',
            r'03\.99\.00M82.01',
            r'05\.02\.0JM3048.01',
            r'05\.02\.0JM9065.01',
            r'06\.02\.00C\d{5}\.\d{2}',
            r'06\.10\.01\.\d+'
        ]
        if not re.fullmatch(r'[A-Z0-9]+(?:\.(?:\d+|ERR[2-9]?))?|' + '|'.join(exceptions), piece_num):
            raise ValueError(f"{txt.as_posix()}:{i + 1} : invalid piece_num format '{piece_num}'")

        if piece_num in existing:
            print(f"{txt.as_posix()}:{i + 1} : duplicate {piece_num}, first seen on line {existing[piece_num]}")
        else:
            existing[piece_num] = i + 1
        canonicalize_piece_num(Piece(piece_num, txt.parent.parent.name, txt.parent.name))

        csv_data += f"{quantity},{piece_num}\n"

    if len(lines) != 2 * len(existing):
        raise ValueError("inventory has duplicates")

    return csv_data, total, unique


class Args(argparse.Namespace):
    dirs   : list[Path]
    dry    : bool = False
    reverse: bool = False


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="inventory.txt to inventory.csv", add_help=False)
    parser.add_argument('--dry', action='store_true', help="do not write output file")
    parser.add_argument('-r', '--reverse', action='store_true', help="reverse operation i.e. do csv to txt")
    parser.add_argument('dirs', type=Path, nargs='+', metavar='dir', help="dir with inventory file")
    args = parser.parse_args(namespace=Args())

    for dir in args.dirs:
        input = dir / f'inventory.{"csv" if args.reverse else "txt"}'
        print(f":: processing {input.as_posix()}")
        if not input.exists():
            print(":: skipped (does not exist)")
        else:
            data, total, unique = parse_csv(input) if args.reverse else parse_txt(input)
            output = dir / f'inventory.{"txt" if args.reverse else "csv"}'
            if args.dry:
                print(f":: skipped saving as {output.as_posix()} (dry mode)")
            else:
                output.write_text(data, newline='\n')
                print(f":: saved as {output.as_posix()} (total={total}, unique={unique})")

    print(":: done")
