"""Verify the packaged Windows worker with a synthetic key under a temporary user profile path."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys
import subprocess
from tempfile import TemporaryDirectory


def request(executable, environment, kind, **fields):
    payload = json.dumps({'v': 2, 'id': 1, 'kind': kind, **fields}).encode()
    result = subprocess.run([str(executable)], env=environment, input=struct.pack('>I', len(payload)) + payload,
                            capture_output=True, check=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.stderr == b''
    stream = result.stdout

    def unpack(data):
        size, = struct.unpack('>I', data[:4])
        assert 1 <= size <= 256 * 1024
        return json.loads(data[4:4+size]), data[4+size:]

    hello, stream = unpack(stream)
    reply, remaining = unpack(stream)
    assert hello == {'v': 2, 'kind': 'hello'} and not remaining
    return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'app/src'))
    from ai_quiz_overlay.credentials import load_api_key
    windows = Path(os.environ['SystemRoot'])
    with TemporaryDirectory(prefix='naiwa-dpapi-') as profile:
        env = {**os.environ, 'APPDATA': profile, 'LOCALAPPDATA': profile,
               'PATH': os.pathsep.join(map(str, (windows / 'System32', windows))),
               'NAIWA_M2_FIXTURE_ORIGIN': 'http://127.0.0.1:1'}
        key = 'synthetic-dpapi-roundtrip-only'
        assert request(args.worker, env, 'health')['data']['credential'] == 'missing'
        assert request(args.worker, env, 'save_key', key=key) == {'v': 2, 'kind': 'saved', 'id': 1}
        profile_path = Path(profile) / 'AIQuizOverlay'
        encrypted = (profile_path / 'api_key.bin').read_bytes()
        assert bytes(key, 'ascii') not in encrypted
        assert load_api_key(profile_path / 'api_key.bin') == key
        assert request(args.worker, env, 'health')['data']['credential'] == 'configured'
        config = profile_path / 'config.json'
        config.write_text('{"schema_version":1,"base_url":"http://127.0.0.1:1"}', encoding='utf-8')
        assert request(args.worker, env, 'health')['code'] == 'config_error'
        assert config.read_text(encoding='utf-8') == '{"schema_version":1,"base_url":"http://127.0.0.1:1"}'
        print(json.dumps({'missing_initial': True, 'dpapi_file_encrypted': True,
                          'configured_redacted': True, 'legacy_dpapi_decrypts': True, 'unsafe_origin_refused': True,
                          'legacy_config_preserved': True}))


if __name__ == '__main__':
    main()
