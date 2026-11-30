# M0 迁移可行性验收报告

2026-11-30 · 分支 `feat/modern-stack-migration` · 回退点 `baseline/modern-stack-m0`（`5e0aea0`）· 原型检查点 `c6796bb`。本报告区分 Windows 1.0.0 基线、浏览器前端、独立 Win32 探针和待运行的 Tauri 原生壳。

## 一、当前状态与原型范围

P4–P7 旧版验收可查阅 [发布报告](../../../RELEASE_REPORT.md)。`app/`、`pet-src/`、`protocol/` 和 Python 哈希锁均与基线标签一致，桌面主包重新校验 SHA-256 一致。功能、遗留事项、代码如何迁移及后续门槛已登记在 [迁移方案](../../../MIGRATION_PLAN.md)；运行职责、授权边界和退出策略见 [架构](../../../ARCHITECTURE.md)。

本阶段交付独立的 React/TypeScript/Tailwind/Motion/Vite 原型。实现聊天、Markdown 标题/列表/代码、离线模拟分片、停止、新建、设置、三种主题、减少动画、窄窗口和窗口壳用的拖动/缩放入口。使用基线颜色令牌和原版头像资产。shadcn/ui 留在组件规范阶段，M0 用小型原生控件验证交互，避免提前扩大测试面。窗口能力、裁切和渲染在 Tauri 壳中的结合仍待验证。

## 二、环境

| 项目 | 结果 |
| --- | --- |
| Host | Apple Silicon `arm64`；Parallels CLI 27.1.0 (58756)，`--current-user` 进入 Windows Session 1 |
| Windows | Windows 11 Pro ARM64 build 26200，原生 HWND 测得 DPI 192，对应系统 200% |
| WebView2 | 158.0.4370.45，`AA64`，已安装。Windows Edge 浏览器用于原型的本机渲染测试，与 Tauri 内嵌 WebView2 验收分开。 |
| Python | 3.11.9 `win-amd64`，PySide6 6.12.0。现有 Python 业务和模型依赖能继续作为 x64 参考。 |
| .NET | 10.0.404 x64 SDK 可用。以 `net10.0-windows` 试编译桌宠源码副本，旧 `System.Web.Script.Serialization` 导致五处 `CS0234`。旧 net40 成品不受试验影响。 |
| Node / 包管理 | Mac Node 26.12.1 arm64、npm 11.20.0、pnpm 12.23.0、Yarn 1.22.22；Windows PATH 与常规安装目录未找到可用 Node/npm/pnpm。Windows 前端验收使用 Mac 构建的静态文件。 |
| 原型锁定依赖 | Tauri API/CLI 2.13.0，Rust 清单固定 `tauri 2.13.0`、`tauri-build 2.8.0`，两者最低 Rust 1.92。React 19.3.1、TypeScript 6.0.3、Vite 8.4.0、Tailwind 4.3.5、Motion 14.14.0。npm 审计返回 0 条已知漏洞。 |
| Rust / Windows 构建 | Mac `tauri info` 未发现 Rust/Cargo；实际 `tauri build --target x86_64-pc-windows-msvc --no-bundle` 在 `cargo metadata` 处因 Cargo 缺失退出 1。Windows PATH 和常规用户/系统安装位置未发现 Rust/Cargo、MSVC、vswhere 或 Windows SDK 库。未生成 Cargo.lock、原生程序或安装器。 |

Tauri 官方 Windows 条件是 Microsoft C++ Build Tools 与 WebView2。Microsoft 提供 ARM64 Windows 主机的 x64 MSVC 目标。当前有 x64 .NET/Python 的实测，这项证据不能代替 MSVC 与目标 WebView2 组合的实机运行。 [Tauri 环境](https://v2.tauri.app/start/prerequisites/)、[Microsoft ARM 主机开发工具](https://learn.microsoft.com/en-us/visualstudio/install/visual-studio-on-arm-devices?view=visualstudio)

## 三、测试总览

| 测试 | 通过 | 失败 | 跳过 | 证据 |
| --- | ---: | ---: | ---: | --- |
| 旧版 Python 全量，复用同提交 | 553 | 0 | 0 | Python (local evidence archive)，332.213 秒 |
| 旧版 Windows AMD64 构建，复用同提交 | 1 | 0 | 0 | 构建 (local evidence archive)，P7 实测 0 警告、0 错误 |
| 桌宠旧成品，M0 重跑 | 98 | 0 | 0 | 桌宠 (local evidence archive) |
| 现有命名管道，M0 重跑 | 93 | 0 | 0 | C# 桥接 (local evidence archive) |
| 旧成品关键 GUI，复用同提交 | 7 | 0 | 0 | P7 用户会话 (local evidence archive)，M0 另重跑启动和性能 |
| 新合成 Python 帧夹具，Windows | 3 | 0 | 0 | Windows 验证 (local evidence archive)，最终复跑 1.038 秒 |
| 新前端浏览器交互组，Mac | 4 | 0 | 0 | 浏览器 (local evidence archive)；Windows Edge 另完成两张 2× 截图 |
| .NET 10 桌宠副本编译探针 | 0 | 1 | 0 | 编译边界 (local evidence archive)，五个同类旧 API 错误 |
| Tauri AMD64 本机工具链构建尝试 | 0 | 1 | 0 | 阻塞 (local evidence archive)，未进入 Rust 编译 |

第三方 Windows GUI 自检全部使用合成数据。没有读取真实账号、凭证或私人配置。旧包测量只写临时 profile；浏览器只访问本地前端，预览为内容区渲染。Mac 与 Windows 浏览器的截图均已实际检查。

## 四、关键能力判定

| # | 能力 | M0 结果 |
| ---: | --- | --- |
| 1 | Tauri 窗口启动 | 待验证，构建在 Cargo 缺失时停止。React 在 Mac Chrome 和 Windows Edge 都已渲染。 |
| 2 | 置顶 | 独立 Windows Win32 测试通过，读回 `WS_EX_TOPMOST`；Tauri 壳中的置顶待实际验收。 |
| 3 | 全局快捷键注册 | Win32 用户会话的测试组合可注册和释放；Tauri 插件接线待验。 |
| 4 | 跨进程快捷键冲突 | Win32 独立进程返回 1409，释放后重注册成功。Tauri `isRegistered` 只回答本应用，后续据实际注册结果判冲突并保留事务回滚。[Tauri API](https://v2.tauri.app/reference/javascript/global-shortcut/) |
| 5 | 无边框拖动与缩放 | Tauri 配置与八边缘入口已搭建；独立 Win32 窗口按指定坐标移动和缩放，Tauri 鼠标拖动待验。 |
| 6 | 圆角和透明 | 浏览器内控件圆角与边界已自审；DWM 请求返回 `S_OK`，尚未观察 Tauri 外框透明像素和命中区。 |
| 7 | 不抢焦点 | `WS_EX_NOACTIVATE` 和 `SWP_NOACTIVATE` 的独立探针通过。待验 Tauri 壳上的展示、键盘焦点和交互切换。 |
| 8 | 200% 显示缩放 | Windows 实际系统 DPI 192；Edge 截图 2000×1400 对应 2×。Chrome 测得 1×、1.25×、1.5×、2×，均检查超宽情况；Tauri WebView 像素映射待验。 |
| 9 | React 界面渲染 | Windows Edge 与 Mac Chrome 已实际渲染简体中文、主题、对话和控件。 |
| 10 | 动画 | Mac Chrome 无头样本 45 帧，近 16.7 ms；交互测试完成过渡/减少动画。Windows Tauri GPU 合成和长时间动画未覆盖。 |
| 11 | 系统托盘 | 旧 P7 AMD64 成品的托盘验收包括显隐与退出。M0 测量的一轮重复采样自动定位托盘退出菜单失败，最终基线测量通过受控父进程退出验证清理。新 Tauri 托盘待验。 |
| 12 | Rust 安全调用 Python | 合成 Python 子进程通过退出、帧大小和未知命令测试。Rust 启动、身份绑定和跨进程取消待验。 |
| 13 | Rust ↔ C# 管道 | 旧桥接 93 项通过。Rust/Python 与 C# 的新增负责边界已设计，Rust 端进程互操作待验。 |
| 14 | Python 模拟分片 | Windows 下确认三个有序 JSON 分片、完成帧、无 stderr 和正常退出。 |
| 15 | 进程清理 | 旧版测量三次均验证父进程终止后桌宠退出。M0 Python 夹具正常结束。Tauri 的完整进程树清理待验。 |
| 16 | Windows x64 产物 | 旧包 PE 核对证据保留；本次新建的是浏览器前端构建。新 Tauri PE 未生成，需 Rust/MSVC x64/SDK。 |

真实中文输入法候选窗口、物理 x64、Windows 10、付费 API、麦克风、混合 DPI、多屏实际捕获和长时间压力仍待验。同用户可调用 Windows API，原型现阶段仅暴露对应窗口的四项动作，正式授权最小集需运行后用负面测试确认。[Tauri 核心权限](https://v2.tauri.app/reference/acl/core-permissions/)

## 五、性能与体积

| 指标 | 旧版 Windows 1.0.0 | M0 前端与原生壳验证边界 |
| --- | --- | --- |
| 启动 | 三次创建进程到 `app_started` 为 6.250、7.000、5.672 秒，中位 6.250 秒；桌宠信任建立为 12.406、15.188、11.829 秒，中位 12.406 秒 | 无可计量的 Windows Tauri 进程 |
| 待机 CPU | Windows 实测 60.03 秒，单逻辑核心为主程序 4.27%、桌宠 10.93% | Windows Tauri 未测 |
| 内存/句柄 | 主 184.3→182.2 MiB、1028→993 个句柄；桌宠 385.5→459.6 MiB、937→925 个句柄 | Windows Tauri 未测 |
| GPU | GPU Engine 计数器存在，未提供匹配两进程 PID 的行 | 无有效可比读数 |
| 常驻进程 | 本次测量范围内为两个本项目进程，官网组件未开 | Tauri/Python/桌宠和 WebView2 工作者须按最终进程树重计 |
| 帧间隔 | 此次旧版测试未采集 | Mac Chrome 无头采样 45 帧，中位约 16.7 ms，P95 约 16.7 ms，最大约 16.8 ms |
| 构建体积 | 旧 Windows x64 完整 ZIP 252,693,159 字节 | Vite 前端约 522 KB 累计 JS/CSS，另有小图标。不含本机壳、语音、桌宠及运行时，体积没有可比结论。 |

所有启动样本使用相同合成配置且分别隔离。首次自动试验假定启动即显示，等待失败后改用稳定的 `app_started` 标记和窗体状态。正式性能样本将受控父进程终止安排在计量之后，退出正常路径沿用 P7 独立验收。内存是工作集，不据一段短采样判断泄漏。实际记录见 旧版测量 (local evidence archive)。

## 六、M0 交付与 M1 前置

- [迁移计划](../../../MIGRATION_PLAN.md)、[架构](../../../ARCHITECTURE.md)、[唯一进度](../../../PROGRESS.md)、[原型源码](../../../../prototypes/modern-m0) 与本目录各项证据。
- 桌面预览包 `奶蛙预览-2026-11-30-M0.zip`，附 6 张合成渲染图和说明；单列的浏览器构建 ZIP 包含 Vite 静态文件。
- M1 首先集中批准所需 Rust 与 Windows x64 MSVC/SDK 工具链，之后由代理配置与验证。在原阈值下复跑实际 Tauri 启动、拖动/缩放、置顶/焦点、通知区、冲突/回滚、AMD64 PE、Python/C# 最小通信和退出。随后才接入产品模块。
