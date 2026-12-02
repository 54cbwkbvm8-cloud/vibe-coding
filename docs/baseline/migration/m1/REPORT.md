# M1 Windows 原生验收记录

2026-11-30 · 分支 `feat/modern-stack-migration` · 状态 WIP

## 工具链初始检查

| 项目 | 观察结果 |
| --- | --- |
| Windows | Parallels Windows 11 ARM64 build 26200，交互用户 Session 1。已安装的 WebView2 为 ARM64，M0 对实机壳的运行未通过。 |
| 磁盘 | 工具安装前 Windows C 盘空闲 44,584,521,728 字节，已用 228,572,667,904 字节。宿主约 42 GiB 空闲。查询未列出 VM 快照，本阶段未建立快照。 |
| Node LTS | Windows ARM64 24.22.3，npm 11.19.1，放在 VM 项目目录。ZIP 与 Node 官方 SHA-256 一致，node.exe 的 OpenJS Foundation Authenticode 状态为 Valid。 |
| Rust | rustup 1.29.3，将 Rust 1.100.1 安装于项目目录。Rustc 宿主 aarch64-pc-windows-msvc，已添加 x86_64-pc-windows-msvc，兼有 rustfmt、Clippy。官方 rustup-init SHA-256 与下载文件一致。 |
| Visual Studio 2022 Build Tools | Microsoft Corporation Authenticode 状态为 Valid。以正常 Windows 提升流程启动官方安装器，仅请求 MSVC x86/x64 与 Windows 11 SDK 26100。 |
| 现有组件 | 保留 x64 Python 3.11.9、PyInstaller 6.22.3、.NET SDK 10.0.404 和原 P7 构建资源。已在 VM 生成测试 Python onedir，尚待与应用联调。 |

来源：[Node LTS](https://nodejs.org/uk/blog/release/v24.22.3)、[Rust 安装](https://rust-lang.org/install)、[Windows MSVC 目标](https://doc.rust-lang.org/nightly/rustc/platform-support/windows-msvc.html)、[Microsoft ARM64 主机构建](https://learn.microsoft.com/en-us/visualstudio/install/visual-studio-on-arm-devices?view=visualstudio)、[Tauri 前置条件](https://v2.tauri.app/start/prerequisites/)。

## 2026-12-02 续接记录

- 首次真实 Tauri 构建经过 Windows Vite 生产构建，进入 Rust 编译后因 ARM64 构建脚本链接到 AMD64 库而失败。关键诊断为 LNK4272（ARM64 目标与 AMD64 库不兼容）与 LNK1120。通过官方 rustup 安装同版本 x86_64-pc-windows-msvc 宿主，构建脚本、MSVC 与目标均使用 AMD64。Rust 项目依赖锁已经形成。
- Build Tools 注册版本 17.14.37906.3，开发者命令行显示 17.14.45，MSVC 目录版本 14.44.35207，Windows SDK 实际具有 10.0.26100.0 AMD64 库。安装器记录立即完成时 C 盘空闲 36,663,169,024 字节，较会话初测减少 7,921,352,704 字节。重启后的空闲值为 47,171,952,640 字节，VM 其他运行态变化会影响此值。
- 旧 Python 在 Windows 共 553 项，553 通过、0 失败、0 跳过，328.868 秒，适用于与基线相同的旧代码。桌宠可执行程序自检 98 通过。桥接自检与 Rust 编译并行时在限流断言提前失败，89 项通过后退出 1，待空载复验。旧桥接断言未改。
- Mac TypeScript、ESLint、生产前端构建通过，Vitest 9 项通过，实际 Chrome 的 Markdown、主题、组件弹层键盘、四档浏览器 DPR、流式交互等 5 组通过。初次浏览器主题用例用 DOM click 模拟，Radix Tabs 依赖鼠标按下，改为 Chrome CDP 原生指针后通过。以上是前端证据。
- 20 个桌宠素材及许可文件与 P7 的 SHA-256 清单一致。Python Sidecar onedir 与旧桌宠暂存于隔离的 VM M1 目录。UI 自动化截图工具为 Pillow 13.0.0，独立测试目录安装，采用 PyPI 对应 CPython 3.11 AMD64 wheel 的 SHA-256 `d7710eb676e9bb68965cb045be0d333b4c0d7f9dfbaa7fbf121385b1588683d3`。测试工具许可 MIT-CMU。

## Windows 原生初验

- Tauri CLI 2.13.0 在 Windows 用户会话成功生成 AMD64 Release。首次成功完整编译 11 分 13 秒，缓存构建 1 分 10 秒。候选主程序 PE 机器码 `0x8664`、PE32+、GUI 子系统 2、文件版本 0.2.0；Python 为 Console 子系统 3，C# 为 GUI 子系统 2。候选 stage 73 个文件，共 224,488,035 字节，所有携带的 PE/DLL/PYD 通过架构检查。最终文件以发布前再扫为准。
- 已观察到 200%（HWND DPI 192）下的真实 WebView2 编辑框和中文内容，验证 HWND 可见、置顶、实际非客户区顶边仅 2 物理像素。Tao 源码说明未装饰窗体会保留用于系统尺寸处理的样式位，测试依据改为实际非客户区与复核截图。用户会话同时完成快捷键在其他进程占用后的重试、隐藏/唤出及重复启动回到原 HWND。
- 原生自动化先等待 HWND 可见和编辑框可访问再采图。独立 GDI HWND 截图对 WebView2 合成画面产生单色帧；使用拥有的合成底窗和已绘制 Tauri 窗口的可见区域采集，产物逐张审查。未就绪时可能看到底层窗口的诊断试拍已移出证据。
- 最终 ZIP 前的二进制审查发现初始原生 Rust exe 与旧 C# exe 带有开发机用户路径。正式测试包重建采用 Rust 路径映射及 C# 去 PDB。初始候选仅供 VM 内功能诊断，最终文件必须通过账号路径标记检查。原 P7 包和原桌宠源码不动。
- Vitest 测试更新为 11 项通过。新增两项为 capability 和发布 CSP 的配置回归。npm audit 返回 0 条已知漏洞，结果仅覆盖查询时的软件包登记。
