# M1 Windows 原生验收记录

2026-12-02 · 分支 `feat/modern-stack-migration` · 部分通过（WIP）

## 工具链初始检查

| 项目 | 观察结果 |
| --- | --- |
| Windows | Parallels Windows 11 ARM64 build 26200，交互用户 Session 1。已安装的 WebView2 为 ARM64，M0 对实机壳的运行未通过。 |
| 磁盘 | 工具安装前 Windows C 盘空闲 44,584,521,728 字节，已用 228,572,667,904 字节。宿主约 42 GiB 空闲。查询未列出 VM 快照，本阶段未建立快照。 |
| Node LTS | Windows ARM64 24.22.3，npm 11.19.1，放在 VM 项目目录。ZIP 与 Node 官方 SHA-256 一致，node.exe 的 OpenJS Foundation Authenticode 状态为 Valid。 |
| Rust | rustup 1.29.3，将 Rust 1.100.1 安装于项目目录。Rustc 宿主 aarch64-pc-windows-msvc，已添加 x86_64-pc-windows-msvc，兼有 rustfmt、Clippy。官方 rustup-init SHA-256 与下载文件一致。 |
| Visual Studio 2022 Build Tools | Microsoft Corporation Authenticode 状态为 Valid。以正常 Windows 提升流程启动官方安装器，仅请求 MSVC x86/x64 与 Windows 11 SDK 26100。 |
| 现有组件 | 保留 x64 Python 3.11.9、PyInstaller 6.22.3、.NET SDK 10.0.404 和原 P7 构建资源。已在 VM 生成测试 Python onedir，联调结果见下。 |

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
- 最终 Mac 核验复跑 TypeScript、ESLint、生产构建、Vitest 11 项和 Chromium 5 组，均通过。两项新增安全配置用例覆盖 capability 和发布 CSP。Vite 报告主 chunk 579.58 kB 的体积提示。npm audit 返回 0 条已知漏洞，范围限定为查询时的锁文件软件包登记。前端复跑 (local evidence archive)

## 去路径测试构建与原生流式回归

- 最终测试 ZIP `奶蛙-M1-Windows-x64-测试构建-2026-12-02.zip` 为 206,835,436 字节，SHA-256 `041074ff7088b7dab625512c2cc569e557bf8772bfdacfbe0b220acbce805131`。73 个随包文件均通过摘要清单检查，另有 README 和清单文件。Windows 实际中文目录解压复查通过。发布 stage 扫描未找到构建账号标记。
- Tauri 0.2.0 主程序 SHA-256 `5b6c616cec06e739e40c444bd81484d9c534bf6c48da65e6363c597e7cbd2e5c`。文件类型及完整原生库检查见 发布 PE (local evidence archive)。原桌宠 C# Release 在隔离目录以现有 .NET Framework 4.0 源代码重建，0 警告、0 错误。
- Windows 用户桌面输入 Unicode 合成问题，真实 Rust 启动 Python AMD64 夹具，分片显示在 WebView2。五个真实画面帧形成动图。C# 桌宠由 Rust 启动，建立可信连接后执行气泡测试命令与两次显隐。细节见 内容联调 (local evidence archive)。
- Windows 单独托盘探针打开实际右键菜单，核对 popup 归属后点击最后一行并观察应用退出 0。含桌宠的组合测试在托盘定位处还曾超时，具体退出和残留结果分开计数。

## Rust 检查与 DPI 环境

- Windows AMD64 Rust `cargo fmt`、`cargo clippy -D warnings` 及 `cargo test` 通过，9 通过、0 失败、0 跳过。测试调用真实冻结 Python 和重建的原桌宠。覆盖 Python Unicode 独立请求、退出、超时、取消、异常与重启，C# 命名管道可信握手、显隐事件、气泡状态、重连、异常退出及管理端关闭。另测错误帧、重复键、超限、导航来源与 Windows 发行协议。Rust 测试 (local evidence archive)
- 在真实 Windows 显示设置确认当前 200% 来源为自定义缩放。系统界面要求「关闭自定义缩放并注销」后才可切换档位。本轮保留当前会话，100%/125%/150% 系统级原生验收未取得结果。Chrome 的四档 DPR 仅用于前端响应式证据。

- 隔离重跑重建的桌宠，桌宠自检 98 通过，桥接自检 93 通过，均退出 0。原限流断言保持原样。

## 当前工具与预览证据

- 复核实际安装的 WebView2 Runtime 为 158.0.4370.45，PE 机器码 `0xAA64`。同一虚拟机内 AMD64 Tauri 已成功启动并渲染，发行树未分发独立 loader DLL，主程序导入表没有 `WebView2Loader.dll`。运行阶段 C 盘空闲 40,677,621,760 字节。
- 最终窄窗实测复核后修复了侧栏文字断行，桌面原生预览为 `奶蛙预览-2026-12-02-M1.zip`。预览 ZIP 1,034,706 字节，SHA-256 `7a8d4bbd24f9ef6e7f345ef38e26a7e3ec89c6b2ba80f917e2382dbd2a2986e1`，已核对 CRC、文件清单、图片和动图帧。追加一张来自 Windows 用户会话的桌宠可信状态截图。[预览对照](PREVIEW.md)
- 额外组合用例已验证同一 AMD64 最终构建普通置顶切换、不抢焦点的快捷键唤出和用户主动输入后获取焦点。早期最大化后 UIA 定位还原按钮失败。最终 ZIP 的独立窗口及内容两组均退出 0。连续执行焦点策略后，自动化仍会无法定位最大化还原控件。独立窗口用例可通过应用还原按钮回到常规窗口。

## 原生窗口和退出补验

| 验收项 | 观察结果 |
| --- | --- |
| 启动、无边框、标题、主题、紧凑窗口 | 通过，来自 Windows 用户会话真实 WebView2。中文标题与托盘品牌图标可见。系统 200% 的客户区已采集并检查。 |
| 任务栏、圆角与透明 | 窗口任务栏标识配置及透明窗配置存在，原生截图检查未见客户区异常矩形。任意壁纸上的透明角与任务栏状态切换缺少独立复核。 |
| 最大化、还原、最小化和拖放 | 通过，核对 HWND 状态。原生最小化后用全局快捷键还原。 |
| 四边四角、最小尺寸、位置保持 | 八向拖拽通过，确认每次只有目标边移动。真实 200% 下拖拽下限观测 946×815 物理像素，配置下限 920×800。窗口位置重启精确恢复至同一坐标。 |
| 全局快捷键与冲突 | 真实外部进程先占用，窗口保持原状；外部释放后可重试注册，随后显示、隐藏和再次唤出通过。 |
| 置顶、焦点与单实例 | 通过，切换检查 HWND topmost。快捷键被动唤出保持原前景窗口，明确点击输入后获得焦点。第二实例唤出原窗口后退出。 |
| 关闭、通知区退出及进程树 | 关闭按钮收起窗口。A/B/C 三组分别从实际通知区菜单退出，主进程退出码 0，这三轮的 WebView2 后代均在 0.5 秒内结束。另做三次 A 组补验，均在 0.5 秒内清空。额外的 60 秒空闲采样中仍有一次 A 组正常退出 3 秒后存在 1 个活跃后代。B/C 的 Python 已在返回合成结果后退出，C 的桌宠在主程序退出时已结束。 |
| 当前测试边界 | Windows 原生 100%/125%/150%、混合 DPI、物理机器、真实 IME 候选、桌宠气泡像素及窗口开关动效逐帧仍待验证。 |

窗口及退出证据 (local evidence archive) · 原生内容联调 (local evidence archive) · 现有桌宠自检 (local evidence archive) · 现有桥接自检 (local evidence archive)

## 旧成品 GUI 回归

同一 Windows 用户会话复跑 P7 成品 7 项检查。前五项通过，包括隔离 PATH、中文附件只读与敏感名称拒绝、音频依赖无录音加载、可信桌宠及可选组件回退、快捷键及单实例。第六项在托盘第二次切换显隐时失败，第七项正常退出未执行。原套餐和断言未改。额外两次诊断仍在第二次操作受阻，暂无证据能证明该动作到达桌宠。历史 P7 的 GUI 7 项绿色结果保留在原报告。本轮旧成品 GUI (local evidence archive)

## 性能与依赖审计

A/B/C 各运行 5 次启动，空闲采样分别为 60.524、60.144、60.579 秒。新旧启动标志和功能负载有差异，数据供 M10 建立同条件基线时参考。CIM 可归因的 WebView2 3D/Copy 引擎整数读数均为 0%。完整进程树 GPU、动画帧耗时和长期运行仍缺可靠采样。[性能数据](PERFORMANCE.md)

Windows AMD64 目标的 RustSec 审计为 0 已知漏洞，锁文件另有 4 个未维护条目，实际 Windows Release feature tree 中均不出现。npm 全锁审计返回 0 条已知漏洞。依赖许可、CSP、导航、任意进程/文件访问边界和路径标记核查范围见 [供应链与审计说明](../../../SUPPLY_CHAIN.md) 及 [威胁模型](../../../THREAT_MODEL.md)。

本阶段保留 WIP。先补当前虚拟机缺少的原生 DPI、动效和长时证据。M2 计划中的 Python 业务解耦尚待授权。
