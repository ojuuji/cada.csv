#! /bin/env python3

import argparse
import gzip
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).parent.parent
RELEASE = 'latest'


def zip_files(dst: Path, files: list[Path], root: Path):
    with zipfile.ZipFile(dst, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file in files:
            archive.write(file, arcname=file.relative_to(root))


def do_csv(out_dir: Path) -> list[Path]:
    archives = []
    for name in ('sets', 'inventories', 'pieces', 'aliases'):
        src = ROOT / 'build' / f'{name}.csv'
        if not src.is_file() or src.stat().st_size == 0:
            raise ValueError(f"{src.name} does not exist or is empty, run 'ccexport.py all' first")

        print(f":: archiving {src.name} ...")
        gz = out_dir / f'{src.name}.gz'
        with src.open('rb') as f_in, gzip.open(gz, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)
        zip = out_dir / f'{src.name}.zip'
        zip_files(zip, [src], src.parent)
        archives += [gz, zip]
    return archives


def do_piece_images(out_dir: Path) -> list[Path]:
    src_dir = ROOT / 'build' / 'pieces'
    files = sorted(src_dir.rglob('*'))
    if not any(f.is_file() for f in files):
        raise ValueError(f"{src_dir.name} does not exist or is empty, run 'ccexport.py piece-images' first")

    print(":: archiving piece images ...")
    tgz = out_dir / 'piece_images.tgz'
    with tarfile.open(tgz, 'w:gz') as archive:
        archive.add(src_dir, arcname=src_dir.name)
    zip = out_dir / 'piece_images.zip'
    zip_files(zip, [src_dir, *files], src_dir.parent)
    return [tgz, zip]


def publish(archives: list[Path]):
    if subprocess.run(['gh', 'release', 'view', RELEASE], capture_output=True).returncode == 0:
        print(f":: updating {RELEASE} release ...")
        subprocess.run(['gh', 'release', 'edit', RELEASE, '--draft=false', '--prerelease'], check=True)
    else:
        print(f":: creating {RELEASE} release ...")
        subprocess.run(['gh', 'release', 'create', RELEASE, '--draft=false', '--prerelease',
                        '--title', RELEASE.capitalize(), '--notes', ''], check=True)

    print(f":: uploading {len(archives)} archives ...")
    subprocess.run(['gh', 'release', 'upload', RELEASE, '--clobber', *archives], check=True)


class Args(argparse.Namespace):
    commands: list[str]


COMMANDS = {
    'csv'         : "upload build/*.csv (run 'ccexport.py all' first)",
    'piece-images': "upload build/pieces (run 'ccexport.py piece-images' first)",
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description=f"package files from build/ and upload them to the unversioned '{RELEASE}' release",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='commands:\n' + '\n'.join(f'  {k:<16} {v}' for k, v in COMMANDS.items())
    )
    parser.add_argument('commands', metavar='command', nargs='+', choices=COMMANDS.keys())
    args = parser.parse_args(namespace=Args())

    with tempfile.TemporaryDirectory(prefix='cada-release-') as tmp:
        archives = []
        for command in dict.fromkeys(args.commands):
            func_name = f'do_{command.replace('-', '_')}'
            archives += globals()[func_name](Path(tmp))
        publish(archives)

    print(":: done")
