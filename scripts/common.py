import argparse
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from configparser import ConfigParser
from functools import cache
import inspect
import os
from pathlib import Path
from PIL import Image, ImageDraw
import re
import shutil
import subprocess
from typing import Any, NamedTuple

Config = dict[str, Any]


class Bom(NamedTuple):
    pdf       : str
    pages     : range
    dpi_forced: int | None = None
    clip      : tuple[int, int, int, int] | None = None


class Piece(NamedTuple):
    piece_num: str
    set      : str
    version  : str

    def __str__(self) -> str:
        return f'{self.set}/{self.version}/{self.piece_num}'


class PieceFormat(NamedTuple):
    pattern    : str
    replacement: str | None = None
    match_full : bool = False


PIECE_NUM_FORMATS = [
    # JT8... and JV.... often use short nums. Do not speculate on the full nums,
    # at least for now.
    PieceFormat(r'JT8\d{3}|JV\d{4}'),
    # Canonical format
    PieceFormat(r'J[A-Z]\d{8}'),
    # Old notation of the previous one e.g. JH2016.01
    PieceFormat(r'(J[A-Z]\d{4})\.(\d{2})', r'\g<1>00\g<2>'),
    # Full version of canonical, omit "201R". Maintain explicit list of sets
    # where it was seen to catch BOM errors.
    PieceFormat(r'(?:C61048|C71012)/.*/(?:201R)(J[A-Z]\d{8})', r'\1', match_full=True),
    # Left/right panels used the same part num with different "color" part and
    # sometimes L/R letters, e.g. JX4045L0019/JX4045R0020. Remove these letters.
    PieceFormat(r'(JX\d{4})[LR](\d{4})', r'\g<1>\g<2>'),
    # Same, old notation
    PieceFormat(r'(JX\d{4})[LR]\.(\d{2})', r'\g<1>00\g<2>'),
    # Prints, patterns
    PieceFormat(r'20[234568]RJ[A-Z]\d{8}'),
    # Maybe same as above
    PieceFormat(r'2050J[A-Z]\d{8}'),
    # Old notation of the previous one e.g. 2050JF9050.01
    PieceFormat(r'(2050J[A-Z]\d{4})\.(\d{2})', r'\g<1>00\g<2>'),
    # CC extension, ".ERR" suffix for unknown pieces
    PieceFormat(r'(20\dR)?J[A-Z]\d{8}\.ERR[2-9]?'),
    # Two sets use "JJ60190002.04" for the red piece which is "JJ60190004".
    # Assume they are the same and use canonical format.
    PieceFormat(r'(C61042|C61043)/.*/JJ60190002.04', 'JJ60190004', match_full=True),
    # Two sets use "JX40330013.05" for the black piece which is "JX40330005".
    # Assume they are the same and use canonical format.
    PieceFormat(r'(C61042|C61043)/.*/JX40330013.05', 'JX40330005', match_full=True),
    # Pieces exclusive for the sets - they include set num in the piece num.
    # Format is 204R<set_num><variation_idx> e.g. 204RC550270006. Mostly (not
    # always) they are combined pieces.
    PieceFormat(r'(.+)/(.+)/204R\1\d{4}', match_full=True),
    # Similar to the above, just without first three digits (maybe by mistake)
    PieceFormat(r'(C71008)/(.+)/R\1\d{4}', match_full=True),
    # Again with the set num in the piece num but 401AR prefix. Cardboard cards.
    PieceFormat(r'(C66022)/1/401AR\1\d{4}', match_full=True),
    # Likely old notation for the pieces exclusive for the sets i.e. these also
    # include set num e.g. 06.02.00C51061.01.
    PieceFormat(r'(.+)/(.+)/06\.02\.00\1\.\d{2}', match_full=True),
    # Exceptions for the above
    PieceFormat(r'204RC000\d{6}'),
    # Pieces in sets for 3+ yo
    PieceFormat(r'(20[25]R)?D[A-Z]\d{8}'),
    # ================ Individual pieces ==================
    # Belt
    PieceFormat(r'(C61009|C81021|C81022|C81052|C81053|C81054)/.*/414AR000M820001', match_full=True),
    # The same belt, old notation
    PieceFormat(r'(C61009|C61010)/.*/03\.99\.00M82\.01', '414AR000M820001', match_full=True),
    # Optical sight
    PieceFormat(r'(C61009|C81053)/.*/205R00GS120001', match_full=True),
    # Cat's arm
    PieceFormat(r'C59061/.*/205RC000340001', match_full=True),
    # Cat's arm
    PieceFormat(r'C59062/.*/205RC000350001', match_full=True),
    # Some piece with USB
    PieceFormat(r'(C66020)/.*/205R\1[0]001', match_full=True),
    # Nerf darts
    PieceFormat(r'C81053/.*/206R0000040039', match_full=True),
    # Nerf darts, old notation?
    PieceFormat(r'C61010/.*/01\.04\.04\.0055', match_full=True),
    # Rope
    PieceFormat(r'C51013/1/06\.10\.01\.000036', match_full=True),
    # Rope
    PieceFormat(r'C51034/1/06\.10\.01\.000050', match_full=True),
    # Rope
    PieceFormat(r'C52013/4/06\.10\.01\.000039', match_full=True),
    # Optical sight
    PieceFormat(r'(C61009|C61010)/.*/03\.99\.00GS12\.03', match_full=True),
    # Wheel
    PieceFormat(r'C61018/X1/05\.02\.0JM3048\.01', match_full=True),
    # Wheel cover
    PieceFormat(r'C61020/1/05\.02\.0JM9065\.01', match_full=True),
    # Rope
    PieceFormat(r'406AR00000000\d\d'),
    # Some fabric
    PieceFormat(r'C67002/.*/414AR0000000004', match_full=True),
    PieceFormat(r'C67001/.*/414AR0000000005', match_full=True),
    PieceFormat(r'C67004/.*/414AR000000000[678]', match_full=True),
    PieceFormat(r'C67007/.*/414AR0000000003', match_full=True),
    # Fabric
    PieceFormat(r'(C67007)/.*/407AR\1[0]001', match_full=True),
    # Spring from the shock absorber
    PieceFormat(r'C61048/.*/304001R0000000072', match_full=True),
    # Axle for train wheels
    PieceFormat(r'C66031/.*/304004R0000000297', match_full=True),
    # Hex key
    PieceFormat(r'C81057/.*/304013R0000000001', match_full=True),
    # Large printed tile, suspicious piece num
    PieceFormat(r'C64011/2/JA3088', match_full=True),
]


def canonicalize_piece_num(piece: Piece) -> str:
    for fmt in PIECE_NUM_FORMATS:
        text = str(piece) if fmt.match_full else piece.piece_num
        if re.fullmatch(fmt.pattern, text):
            if fmt.replacement:
                return re.sub(fmt.pattern, fmt.replacement, text)
            return piece.piece_num
    raise ValueError(f"no formats matched {piece}")


def read_ini(ini: Path) -> Config:
    config = ConfigParser(interpolation=None)
    config.optionxform = str  # type: ignore
    config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')

    return dict(config['root'])


def get_bom(config: Config) -> Bom | None:
    if 'bom' not in config:
        raise ValueError("no BOM spec in config")
    spec = config['bom']
    if spec == 'n/a':
        return None
    match = re.fullmatch(r'(.+\.pdf)\[(\d+)(?:-(\d+))?\]', spec)
    if not match:
        raise ValueError(f"invalid BOM spec: {repr(spec)}")
    pdf = match.group(1)
    pages = range(int(match.group(2)), int(match.group(3) or match.group(2)) + 1)

    dpi_forced = config.get('bom_dpi_forced', None)
    dpi_forced = int(dpi_forced) if dpi_forced else None

    clip = None
    if clip_spec := config.get('bom_clip', None):
        match = re.fullmatch(r'(\d+),(\d+),(\d+),(\d+)', clip_spec)
        if not match:
            raise ValueError(f"invalid bom_clip value: {repr(clip_spec)}")
        clip = (int(match.group(1)), int(match.group(2)), int(match.group(3)), int(match.group(4)))

    return Bom(pdf, pages, dpi_forced, clip)


@cache
def lut_trim(pct: int):
    thresh = int(round(255 * (pct / 100.0)))
    return [0] * (thresh + 1) + [255] * (255 - thresh)


EXTS = {'.avif', '.png', '.jpg', '.jpeg', '.jp2', '.jpx', '.webp'}


def _iter_files(roots: Iterable[os.PathLike]) -> Iterable[Path]:
    for root in roots:
        p = Path(root)
        if p.is_file():
            if p.suffix.lower() in EXTS:
                yield p
        else:
            for fp in p.rglob('*'):
                if fp.is_file() and fp.suffix.lower() in EXTS:
                    yield fp


def _strip_images(files: list[Path]):
    input = b'\n'.join(p.as_posix().encode() for p in files) + b'\n'
    subprocess.run(['exiftool', '-overwrite_original', '-all=', '-@', '-'], input=input, check=True)


def strip_images(roots: Iterable[os.PathLike]):
    files = list(sorted(_iter_files(roots)))

    if len(files) > 1000:
        count = len(files) // 500
        portions = [files[i * len(files) // count : (i + 1) * len(files) // count] for i in range(count)]
        with ProcessPoolExecutor() as executor:
            list(executor.map(_strip_images, portions))
    else:
        _strip_images(files)


def copy_region(src: Image.Image, dst: Image.Image, points: list[tuple[int, int]]):
    if len(points) < 2:
        raise ValueError("at least 2 points are required")

    mask = Image.new('L', src.size, 0)
    draw = ImageDraw.Draw(mask)

    if len(points) == 2:
        draw.rectangle(points, fill=255)
    else:
        draw.polygon(points, fill=255)

    dst.paste(src, (0, 0), mask)


class SetAction(NamedTuple):
    name       : str
    out_dir    : str | None
    runner     : Callable
    description: str
    aliases    : list[str] = []


class SetProcessor:
    class Args(argparse.Namespace):
        action  : str
        dirs    : list[Path]
        parallel: bool = False
        reset   : bool = False

    def __init__(self, actions: list[SetAction], args: Args):
        self._actions = actions
        self._args = args
        self._cur_action: list[str] = []
        self._cur_path: list[Path] = []

    def notify(self, message: str):
        print(f":: {self._cur_action[-1]:8} {self._cur_path[-1].parent.name}/{self._cur_path[-1].name:2} ...{message}")

    def process_set(self, path: Path, action_name_override: str | None = None):
        self._cur_action.append(action_name_override or self._args.action)
        self._cur_path.append(path)

        try:
            action = next(action for action in self._actions if action.name == self._cur_action[-1])

            if action.out_dir is not None:
                out_dir = path / action.out_dir
                if out_dir.exists():
                    if not self._args.reset:
                        self.notify(f"skipped ('{out_dir.name}' directory already exists)")
                        return
                    shutil.rmtree(out_dir)

            kwargs: dict[str, Any] = {}
            if 'notify' in inspect.signature(action.runner).parameters:
                kwargs['notify'] = lambda message: self.notify(message)
            if 'verbose' in inspect.signature(action.runner).parameters:
                kwargs['verbose'] = self._args.verbose
            if 'run_other' in inspect.signature(action.runner).parameters:
                kwargs['run_other'] = lambda action_name: self.process_set(path, action_name)
            else:
                kwargs['path'] = path

            action.runner(**kwargs)

        except Exception as e:
            raise ValueError(f"error running action '{self._cur_action[-1]}' on {path}") from e
        finally:
            self._cur_action.pop()
            self._cur_path.pop()

    @classmethod
    def main(cls, description: str, actions: list[SetAction]):
        parser = argparse.ArgumentParser(description=description)
        parser.add_argument('--parallel', action='store_true', help="parallelize execution")
        parser.add_argument('-r', '--reset', action='store_true', help="remove existing directory")
        parser.add_argument('-v', '--verbose', action='store_true', help="print additional info")

        if len(actions) > 1:
            subparsers = parser.add_subparsers(dest='action', required=True)
            for action in actions:
                subparser = subparsers.add_parser(action.name, aliases=action.aliases, help=action.description)
                subparser.add_argument('dirs', type=Path, nargs='+', metavar='dir', help="directory of the set")
        else:
            parser.add_argument('dirs', type=Path, nargs='+', metavar='dir', help="directory of the set")

        args = parser.parse_args(namespace=SetProcessor.Args())
        if len(actions) == 1:
            args.action = actions[0].name
        else:
            args.action = next((a.name for a in actions for s in a.aliases if args.action == s), args.action)
        proc = SetProcessor(actions, args)

        if args.parallel:
            with ProcessPoolExecutor() as executor:
                list(executor.map(proc.process_set, args.dirs))
        else:
            for path in args.dirs:
                proc.process_set(path)

        print(":: done")
