# 奶蛙的荣光 M1 桌面验证工程

工程使用 Tauri 2、Rust 1.100.1、React、TypeScript、Vite、Tailwind、shadcn/ui 的 Radix 组件模式和 Motion。验证范围包括本地聊天界面、Windows 窗口、合成 Python 流及既有桌宠协议。应用内不会提交真实 AI 请求。阶段通过项以 [M1 实测](../../docs/baseline/migration/m1/REPORT.md) 为准。

## 前端检查

从仓库根目录进入 `desktop/naiwa`。已锁定的 Windows Node LTS 是 24.22.3，npm 11.19.1。

```powershell
npm ci
npm run check
npm run lint
npm test
npm run build
```

`npm run dev` 只在 127.0.0.1:1420 开发预览。开发浏览器使用明确标注的备用合成源。运行实际 Chromium 交互回归时另开一个终端执行 `node tools/browser-smoke.mjs <Chrome可执行文件> <输出目录>`。浏览器 DPR 与系统 DPI 分开记录。生产前端静态资源由 `tauri build` 嵌入原生应用。

## Windows x64 测试构建

准备编译组件 Microsoft Visual Studio Build Tools 2022 的 MSVC x64（已验证目录版本 14.44.35207）、SDK 10.0.26100，以及 WebView2 Runtime。安装锁定的 AMD64 Rust 宿主及 rustfmt、Clippy。ARM64 Windows 可以在 x64 仿真下运行这一组合；安装于项目指定 Cargo/rustup 目录，原 ARM64 工具链可并存。

```powershell
# $workspace 为隔离构建目录。将 Node 放在其 toolchain\node\node-v24.22.3-win-arm64。
$env:RUSTUP_HOME = Join-Path $workspace 'toolchain\rustup'
$env:CARGO_HOME = Join-Path $workspace 'toolchain\cargo'
rustup toolchain install 1.100.1-x86_64-pc-windows-msvc --profile minimal --component rustfmt --component clippy --force-non-host
.\tools\build-windows.ps1 -Workspace $workspace
```

`tools/stage-fixtures.ps1` 用锁定的 x64 Python 3.11.9/PyInstaller 6.22.3 生成合成夹具，并从 P7 桌宠目录复制已核验的素材。用 `dotnet build -c Release -p:NaiwaBundledPet=true` 构建原 net40 桌宠项目，将输出 EXE 作为 `-BundledPetExe` 传给脚本。该构建关闭旧桌宠的测试命令及管道调试路由。普通桌宠工程构建仍可执行原自检和测试夹具。运行 Windows Rust 套件时，可给暂存脚本传入 `-BuildDiagnostics` 生成独立 Python 故障夹具。生产合成进程通过 `NAIWA_M1_PYTHON_FIXTURE` 指定，故障夹具通过 `NAIWA_M1_PYTHON_DIAGNOSTIC` 指定。故障夹具位于 PyInstaller 工作目录，包只取 `stage`。编译输出为 `stage/naiwa-modern.exe`，组件放在 `stage/sidecars/python` 和 `stage/sidecars/pet`。从有效 Windows 用户会话启动程序。全局快捷键为 Ctrl+Alt+F10，关闭按钮收起窗口，通知区菜单可退出测试程序。

从 `desktop/naiwa` 运行 `python tools/package-m1.py <stage> <output> --phase M1.1 --date YYYY-MM-DD` 生成测试 ZIP。打包检查每个 EXE、DLL 和 PYD 的 AMD64 PE32+ 文件头，并生成载荷清单和外部 ZIP 校验文件。生成后应从中文路径解压，验明清单并从 Windows 实际用户会话运行。

为 Rust 进程集成测试设置 `NAIWA_M1_PYTHON_FIXTURE` 和 `NAIWA_M1_PET_FIXTURE` 为这两个冻结可执行文件的绝对路径，然后以 `-Checks` 运行构建脚本。GUI 验收用独立 Python 环境安装 `tools/requirements-native-test.txt`（`--require-hashes`），从 Windows 当前用户会话运行 `tools/native-smoke.py <stage> <output>`。性能采集分别运行 `tools/native-perf.py <stage> <output> --group A|B|C`，会操作 M1 窗口和通知区。同一时段只运行一个桌面样本。

## M1.1 Windows 稳定性回归

从隔离 Windows 用户会话运行 `tools/native-stability.py <bundle> <output> --group A|B|C`。正常退出矩阵逐组指定 `--runs 20 --fresh-runs 5`。窗口连续操作使用 A 组和 `--window-rounds 20`，固定随机种子写入每轮记录。C 组的两种长期用例分别使用 `--idle-minutes 60` 和 `--interactive-minutes 30`。新版三个原生入口和旧版成品探针共用 Windows 用户会话互斥。运行 `python tools/vm/test_native_test_session.py`（从仓库根目录）可检查重复入口和被终止后的锁释放。Parallels 主机 CLI 报错后先核对来宾探针存活，再重启测试队列。

验收文件区分可访问输入、Python 分片和桌宠认证时间。进程追踪器只观测本次测试启动的进程树。运行过程中保持托盘、焦点和原桌宠 IPC 验收均有效。旧成品托盘循环通过 `tools/vm/release_smoke.py <bundle> <private-test-profile> --tray-cycles 30` 运行。

## 数据边界

前端命令仅能修改本应用窗口策略、启停本地测试流和调用固定桌宠动作。两个夹具分别走继承标准输入输出与既有 v1 命名管道。渲染进程不接触 API 密钥、桌宠握手令牌或可执行路径。请用合成内容和专用测试目录。原 Python/Qt 软件独立留在旧工程。
