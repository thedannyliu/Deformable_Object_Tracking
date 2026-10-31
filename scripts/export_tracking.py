"""Export the allowlisted tracking tree without Git history or local research files."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error('Output must be a new directory')
    names = (ROOT / 'configs/publication-files.txt').read_text().splitlines()
    for name in names:
        source = ROOT / name
        if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(ROOT):
            parser.error(f'Invalid publication file: {name}')
    output.mkdir(parents=True)
    for name in names:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    print(f'Exported {len(names)} files to {output}')


if __name__ == '__main__':
    main()
