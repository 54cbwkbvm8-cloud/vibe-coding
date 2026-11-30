"""Capture only the local synthetic prototype in the installed Windows Edge browser."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from threading import Thread


class QuietStaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def main():
    dist, target = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    target.mkdir(parents=True, exist_ok=True)
    edge = next((Path(os.environ[key]) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe'
                 for key in ('PROGRAMFILES(X86)', 'PROGRAMFILES') if key in os.environ and
                 (Path(os.environ[key]) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe').is_file()), None)
    if edge is None:
        raise RuntimeError('installed Edge browser not found')
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietStaticHandler, directory=dist)) as server:
        task = Thread(target=server.serve_forever, daemon=True)
        task.start()
        try:
            for theme in ('light', 'dark'):
                picture = target / f'windows-edge-{theme}-200.png'
                with tempfile.TemporaryDirectory(prefix='naiwa-m0-edge-') as profile:
                    result = subprocess.run([str(edge), '--headless=new', '--no-first-run', '--no-default-browser-check',
                                             '--disable-sync', '--disable-background-networking', '--disable-component-update',
                                             f'--user-data-dir={profile}', '--window-size=1000,700', '--force-device-scale-factor=2',
                                             '--virtual-time-budget=3000', f'--screenshot={picture}',
                                             f'http://127.0.0.1:{server.server_port}/?theme={theme}'],
                                            timeout=45, capture_output=True)
                    if result.returncode:
                        raise RuntimeError(f'Edge screenshot exited {result.returncode}')
                png = picture.read_bytes()
                assert len(png) > 20000 and png[:8] == b'\x89PNG\r\n\x1a\n'
                width, height = struct.unpack('>II', png[16:24])
                assert (width, height) == (2000, 1400)
                print(f'PASS Windows Edge headless {theme} {width}x{height}; browser viewport only', flush=True)
        finally:
            server.shutdown()
            task.join(timeout=5)


if __name__ == '__main__':
    main()
