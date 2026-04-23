from configparser import ConfigParser
from pathlib import Path
import re
from typing import Any, NamedTuple

Config = dict[str, Any]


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
    # Prints, patterns
    PieceFormat(r'20[234568]RJ[A-Z]\d{8}'),
    # Maybe same as above
    PieceFormat(r'2050J[A-Z]\d{8}'),
    # Old notation of the previous one e.g. 2050JF9050.01
    PieceFormat(r'(2050J[A-Z]\d{4})\.(\d{2})', r'\g<1>00\g<2>'),
    # CC extension, ".ERR" suffix for unknown pieces
    PieceFormat(r'(20\dR)?J[A-Z]\d{8}\.ERR'),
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
    # Exceptions for the above
    PieceFormat(r'204RC000\d{6}'),
    # Pieces in sets for 3+ yo
    PieceFormat(r'(20[25]R)?D[A-Z]\d{8}'),
    # ================ Individual pieces ==================
    # Belt
    PieceFormat(r'(C61009|C81021|C81022|C81052|C81053|C81054)/.*/414AR000M820001', match_full=True),
    # Optical sight
    PieceFormat(r'(C61009|C81053)/.*/205R00GS120001', match_full=True),
    # Cat's arm
    PieceFormat(r'(C59062)/.*/205RC000350001', match_full=True),
    # Nerf darts
    PieceFormat(r'(C81053)/.*/206R0000040039', match_full=True),
    # Rope
    PieceFormat(r'(C66013)/.*/406AR0000000036', match_full=True),
    # Rope
    PieceFormat(r'(C66014)/.*/406AR0000000064', match_full=True),
    # Some fabric
    PieceFormat(r'(C67002)/.*/414AR0000000004', match_full=True),
    PieceFormat(r'(C67001)/.*/414AR0000000005', match_full=True),
    PieceFormat(r'(C67004)/.*/414AR000000000[678]', match_full=True),
    # Spring from the shock absorber
    PieceFormat(r'(C61048)/.*/304001R0000000072', match_full=True),
    # Axle for train wheels
    PieceFormat(r'(C66031)/.*/304004R0000000297', match_full=True),
    # Hex key
    PieceFormat(r'(C81057)/.*/304013R0000000001', match_full=True),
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
    config.read_string(f'[root]\n{ini.read_text(encoding='utf-8')}')

    return dict(config['root'])
