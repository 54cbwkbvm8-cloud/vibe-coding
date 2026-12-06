"""Package an isolated Windows AMD64 test build after all PE checks pass."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
from pathlib import Path
import zipfile

from importlib.util import module_from_spec, spec_from_file_location

spec = spec_from_file_location('audit_pe', Path(__file__).with_name('audit-pe.py'))
audit = module_from_spec(spec)
spec.loader.exec_module(audit)

README = """# 奶蛙 {phase} Windows x64 测试构建

双击 `naiwa-modern.exe`。运行目标为 Windows 10/11 x64，需已安装 WebView2 Runtime。
应用中的问题使用合成内容。聊天通过附带的 Python 测试进程返回固定流式分片。
设置可操作 Windows 置顶、紧凑窗口、快捷键和桌宠测试动作。首次使用桌宠可点击「启动桌宠」。
Ctrl+Alt+F10 显示或隐藏窗口，通知区「退出奶蛙」结束应用。

本包仅用于 {phase} 测试。验收结果和范围以同时交付的 {phase} 报告为准。
`SHA256SUMS.txt` 校验包内文件。旁边的 `.sha256` 文件校验 ZIP。
"""


M2_README = """# 奶蛙 M2 Windows x64 测试构建

解压后双击 `naiwa-modern.exe`。目标环境为 Windows 10/11 x64，需已安装 WebView2 Runtime。
Python AI 服务随包提供。应用沿用旧版有效的 DeepSeek 模型、工作模式、超时和 DPAPI 密钥。
可以在「设置 → AI 服务」主动输入新密钥。该操作会更新与旧版共享的 Windows DPAPI 密钥。
使用 API 会产生请求费用。测试使用隔离配置及本地合成数据。

主窗口支持文本问答、继续追问、停止生成和新建对话。桌宠基础操作位于「设置 → 桌宠联动」。
Ctrl+Alt+F10 显示或隐藏窗口。从通知区选择「退出奶蛙」可退出程序。
完整新版会话管理、附件、截图和语音入口将在后续阶段迁移。

本包使用官方 DeepSeek HTTPS 地址。验收用的本地模拟 HTTP 服务有独立构建。
`SHA256SUMS.txt` 校验包内文件。旁边的 `.sha256` 文件校验 ZIP。
"""

M3_README = M2_README.replace("奶蛙 M2", "奶蛙 M3").replace("设置 → AI 服务", "设置 → AI 模型").replace(
    "设置 → 桌宠联动", "设置 → 桌宠"
).replace("主窗口支持文本问答、继续追问、停止生成和新建对话。", "主窗口支持文本问答、继续追问、停止生成、新建对话、Markdown、表格、公式和高亮代码。主题及减少动画选项可保留。")

M4_README = """# 奶蛙 M4 Windows x64 测试构建

解压整个目录后双击 `naiwa-modern.exe`。适用于 Windows 10/11 x64，使用系统 WebView2 Runtime。Python AI 服务与附件解析器随包提供。
在「设置 → AI 模型」可配置官方 DeepSeek 模型、模式、超时与 Windows DPAPI 密钥。主动发送或测试连接可能产生费用。
普通聊天历史默认只在本次运行保留。在「隐私与安全」启用后，普通聊天文本和会话信息会写入本机 SQLite。会话数据库未加密。
附件先在独立子进程只读解析。每条消息最多 5 个文件，发送需确认。图片只发送文件名、格式和大小。截图和语音仍待对应阶段。
通知区「退出奶蛙」结束应用。包内 SHA256SUMS.txt 校验载荷。另附 SHA-256 文件校验 ZIP。
"""

M41_README = M4_README.replace('奶蛙 M4 ', '奶蛙 M4.1 ').replace(
    '会话数据库未加密。', '会话数据库未加密。关闭保存会保留已存历史，需在「隐私与安全」单独确认清除。',
)

PET_TEST_MARKERS = (
    '--test-hooks', '--token-probe', '--capture-watchdog-ms', '--bridge-self-test',
    '--self-test', '--menu-probe', '--drop-test', '--demo', '--probe', '--quit', '--hungry',
    'bubble.query', 'bubble.export', 'bubble.dim',
)


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--date', type=date.fromisoformat, required=True)
    parser.add_argument('--phase', choices=('M1', 'M1.1', 'M1.2', 'M2', 'M3', 'M4', 'M4.1'), default='M1')
    parser.add_argument('--forbid-account', action='append', default=[], help='Account-name marker that must not occur inside shipped binaries.')
    args = parser.parse_args()
    stage = args.stage.resolve()
    root = f'奶蛙-{args.phase}-Windows-x64'
    exe_name = 'naiwa-modern.exe'
    modern_ai = args.phase in ('M2', 'M3', 'M4', 'M4.1')
    worker = 'naiwa-ai.exe' if modern_ai else 'm1-python.exe'
    fixtures = (f'sidecars/python/{worker}', 'sidecars/pet/奶蛙桌宠.exe')
    notices = ('sidecars/python/THIRD_PARTY_NOTICES.txt',) if modern_ai else ()
    parser_worker = ('sidecars/python/naiwa-attachment-worker.exe',) if args.phase in ('M4', 'M4.1') else ()
    for expected in (exe_name, *fixtures, *notices, *parser_worker):
        assert (stage / expected).is_file(), f'component missing: {expected}'
    files = [(file, file.relative_to(stage).as_posix()) for file in sorted(stage.rglob('*')) if file.is_file()]
    records = []
    for file, relative in files:
        if relative != exe_name and not relative.startswith(('sidecars/python/', 'sidecars/pet/')):
            raise ValueError(f'Unexpected file: {relative}')
        suffix = file.suffix.lower()
        trusted_ca = modern_ai and relative == 'sidecars/python/_internal/certifi/cacert.pem'
        if file.is_symlink() or (suffix in {'.log', '.ini', '.sqlite', '.pdb', '.ps1', '.pem'} and not trusted_ca):
            raise ValueError(f'Unexpected test package entry: {relative}')
        if modern_ai and relative.startswith('sidecars/python/'):
            if relative not in (fixtures[0], *notices, *parser_worker) and not relative.startswith(('sidecars/python/_internal/', 'sidecars/python/_attachment_runtime/')):
                raise ValueError(f'Unexpected AI service file: {relative}')
            if any(marker in relative.casefold() for marker in ('pyside', 'shiboken', 'qt6', 'fixture', 'config.json', 'api_key')):
                raise ValueError(f'Non-release AI service file: {relative}')
        if file.suffix.lower() in {'.exe', '.dll', '.pyd'}:
            binary = file.read_bytes()
            if args.phase in ('M1.2', 'M2', 'M3', 'M4', 'M4.1') and relative == fixtures[1]:
                found = next((marker for marker in PET_TEST_MARKERS
                              if any(marker.encode(encoding) in binary for encoding in ('utf-8', 'utf-16-le'))), None)
                if found:
                    raise ValueError(f'Desktop pet contains a test-only entry: {found}')
            for marker in args.forbid_account:
                assert marker and all(marker.encode(encoding) not in binary for encoding in ('utf-8', 'utf-16-le')), f'Build account marker in {relative}'
            machine, subsystem, magic = audit.headers(file)
            assert machine == audit.AMD64 and magic == 0x20b, f'Not AMD64 PE32+: {relative}'
            if relative in (exe_name, fixtures[1]):
                assert subsystem == 2, f'Not a Windows GUI PE: {relative}'
            if relative == fixtures[0]:
                assert subsystem == 3, f'Not a Windows console PE: {relative}'
        records.append(f'{digest(file)}  {relative}')

    args.output.mkdir(parents=True, exist_ok=True)
    package = args.output / f'{root}-测试构建-{args.date}.zip'
    checksum = package.with_suffix('.zip.sha256')
    if checksum.exists():
        raise FileExistsError(checksum)
    with zipfile.ZipFile(package, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file, relative in files:
            archive.write(file, arcname=f'{root}/{relative}')
        readme = {'M2': M2_README, 'M3': M3_README, 'M4': M4_README, 'M4.1': M41_README}
        archive.writestr(f'{root}/README.md', readme.get(args.phase, README.format(phase=args.phase)))
        archive.writestr(f'{root}/SHA256SUMS.txt', '\n'.join(records) + '\n')
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
    checksum.write_text(f'{digest(package)}  {package.name}\n', encoding='utf-8')
    print(f'SIZE_BYTES={package.stat().st_size} VERIFIED_ENTRIES={len(files)}')


if __name__ == '__main__':
    main()
