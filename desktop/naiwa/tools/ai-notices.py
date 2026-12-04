"""Assemble redistribution notices directly from the frozen worker's build environment."""
from argparse import ArgumentParser
from importlib.metadata import distribution
from pathlib import Path
import ssl
import sys

RUNTIME_PACKAGES = ('httpx', 'httpcore', 'anyio', 'certifi', 'h11', 'idna', 'typing-extensions', 'pyinstaller')


def license_files(name):
    metadata = distribution(name)
    files = []
    for location in metadata.files or ():
        basename = location.name.lower()
        if not basename.startswith(('license', 'copying', 'notice')):
            continue
        if not any(part.endswith('.dist-info') for part in location.parts):
            continue
        files.append(location)
    if not files:
        raise RuntimeError(f'Missing redistribution license for {name}')
    return metadata.version, [metadata.locate_file(path).read_text(encoding='utf-8-sig') for path in sorted(files)]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    root = Path(sys.base_prefix)
    python_license = next((root / name for name in ('LICENSE.txt', 'LICENSE') if (root / name).is_file()), None)
    if python_license is None:
        raise RuntimeError('Missing CPython redistribution license')
    openssl_version = ssl.OPENSSL_VERSION.split()[1]
    openssl_license = Path(__file__).resolve().parents[1] / 'sidecars' / 'licenses' / f'openssl-{openssl_version}.txt'
    sections = [
        'Naiwa M2 Python Sidecar third-party notices',
        'CPython ' + sys.version.split()[0],
        python_license.read_text(encoding='utf-8-sig').strip(),
        ssl.OPENSSL_VERSION,
        openssl_license.read_text(encoding='utf-8-sig').strip(),
    ]
    for name in RUNTIME_PACKAGES:
        version, notices = license_files(name)
        sections.append(f'{name} {version}\n\n' + '\n\n'.join(text.strip() for text in notices))
    args.output.write_text('\n\n'.join(sections) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
