# M1.1 基础架构稳定性与验收

2026-12-02 至 2026-12-03，分支 `feat/modern-stack-migration`，状态 WIP。回滚标签仍指向 `5e0aea0`，M1 继承点为 `9971b5b`。

## 旧版托盘

固定的原 P7 测试包、同一 Windows 会话、隔离配置。迁移前后比较的原脚本 SHA-256 均为 `70b2c07e74510c32088c6941440cc952c892a03de906189d54e3ecdbdcd92125`。两个基线试次均在第二次右键时命中前次 Qt 弹层。现有 Qt 动作触发后主动关闭托盘菜单，再发送显隐信号。实际 QMenu 用例先失败后通过。修复成品在连续运行中完成 26 轮，每轮确认隐藏、恢复、一个可见助手和一个托盘图标。第 27 轮 Qt 菜单项未定位，正常退出断言未到达。另修正了 Windows 可能缓存关闭的溢出面板图标矩形的测量路径，输入前检查真实命中的 Explorer 窗口。早期独立复跑在第六项菜单定位失败。12 月 3 日的定位修正后，独立复跑原 P7 七项全部通过，包括托盘显隐及两进程正常退出。后续两次专项分别完成 10 和 11 轮。测试都在下一轮发出右键前未获得可核实的通知区命中，未到达正常退出检查。另一轮达到 1 循环，下一轮的已打开溢出面板内未取得有效点位。之前 26 轮的结果单列。12 月 3 日的新版 A 组探针抓到通知区重新排版，曾在 Shell 图标水平边界更新后按旧位置发出点击（x=3052，图标随后位于 x=3060–3124）。探针已改为移动指针后再次读图标区域和命中窗口，再发出鼠标事件。根因追踪 (local evidence archive) · 26 轮 GUI 证据 (local evidence archive) · 最新 P7 七项回归 (local evidence archive) · 12 月 3 日 10 轮 (local evidence archive) · 11 轮与探针失败 (local evidence archive) · 第 2 轮实际命中诊断 (local evidence archive)

## 连续窗口

原 M1 成品在焦点策略之后复现最大化后 UIA 控件树不可用。当时 IsZoomed 为真，报告了 3600×2164 的客户区，HWND 外框仍为原坐标，焦点不在程序。Win32 直接唤出绕过了 Tao 的 VISIBLE 标志。同一窗口的下一次框架样式更新会重新隐藏窗口。0.2.1 先尝试刷新非客户区仍复现隐藏；改由 Tauri 管理 focusable 和 show 后，真实完整序列通过。连续专项使用单独的 WinForms 合成输入窗验证焦点转移。12 月 3 日的第 1 轮在最大化和还原后卡于从托盘恢复最小化的窗口，随后修正左键还原路径，复测完成 2 轮，第 3 轮仍卡在 Explorer 命中。另一次复跑在第 2 轮点击后仍最小化，现有记录无法确认该次点击是否到达目标图标。固定种子的组合检查未到达。原生回归 (local evidence archive) · 连续专项试次 (local evidence archive) · 另一次原生窗口试次 (local evidence archive)

## 进程

0.2.1 初轮 C 组在交互会话进行合成 Python 流和原桌宠可信认证，正常点击托盘退出。保留实际进程句柄，确认主程序、6 个 WebView2 后代、C#、Python 及其所属的 `conhost.exe` 全部已退出。Python 及控制台宿主在点击退出前即结束。另一次 C 组强制结束宿主时，桌宠在 54.6 毫秒内退出，最迟的 WebView2 后代约 1.632 秒。该试次的 Python 已正常结束，活跃 Python 的退出另通过 Rust 阻塞夹具验证。前述正常退出试次中，WebView2 最迟于退出请求后约 1.053 秒结束。M1 那次只留计数的旧异常无法追溯身份。12 月 3 日坐标修正后，A 组五次短对照中三次正常退出、两次未打开菜单。未打开菜单的试次经测试清理，单列记录。后续 A 组 20 次内有 15 次完成原生托盘退出，5 次探针未走完。15 次正常退出和 5 次诊断清理观察到的 140 条进程身份均已终止。A 组该批正常退出最迟观察到 446.194 毫秒。第二批 A 组 7/20 正常退出，另外 13 次均在 Explorer 图标识别或应用托盘菜单弹出前终止。两批分列。要求任务栏坐标匹配本应用通知图标名称后，A 组独立短测 5/5 正常退出。更新通知区定位后，B 组 20/20 正常完成，实际 Python 流均在退出前结束。180 条已观测进程记录全部终止，退出请求后的最长观察延迟为 327.223 毫秒。C 组 20 次启动均通过 Python 与桌宠握手，16 次正常托盘退出，4 次探针失败时未定位到可点击的通知区匹配。全部 200 条进程身份均已终止，正常请求后的最迟观察延迟为 906.183 毫秒。正常退出身份与时间戳 (local evidence archive) · 宿主异常终止 C 组 (local evidence archive) · [生命周期说明](LIFECYCLE.md) · A 组短对照 (local evidence archive) · A 组 20 次 (local evidence archive) · A 组第二批 (local evidence archive) · A 组严格图标身份短测 (local evidence archive) · B 组 20 次 (local evidence archive) · C 组 20 次 (local evidence archive)

## GUI 自动化会话隔离

Parallels CLI 返回 `PrlJob_GetResult: Invalid argument` 后重新检查 Windows Session 1，发现两个同一验收队列的实际探针进程。该轮另有一个脱离已退出探针的测试应用宿主。仅按本轮测试身份清理，复查两个计数均为 0。此时段未完成的启动和操作不列入产品回归通过。已加入用户会话级互斥和目标窗口前景检查。8 条实际 Windows 验证覆盖四个入口的并发拒绝及强制终止持有者后的释放。复现、清理及竞态验证 (local evidence archive) · [Windows 会话命名空间](https://learn.microsoft.com/en-us/windows/win32/termserv/kernel-object-namespaces)

在互斥保护下首次复跑，A 组到可见 HWND 为 7.527 秒，WebView2 可交互上界 32.982 秒，第一轮之后未取得「当前对话」控件。C 组启动了已归属的桌宠进程，但未在原界限内获得桌宠 HWND，故未进入交流部分。Mac 同时观测 10 个逻辑 CPU、1/5/15 分钟运行队列均值约 14.52/11.87/8.46。该批与此前约 2–3 秒的实测分列，未修改原断言或超时。窗口探针 (local evidence archive) · C 组启动探针 (local evidence archive)

同一环境下尝试复用 PowerShell UIA 进程，两次独立协议试次均在首个查询超时，连无效 HWND 的否定测试也未及时返回。实验代码已撤回，保留原 UIA 路径。

加锁后高负载 A 组 20 次，16 次正常退出，3 次编辑框未及时出现，1 次实际选择退出后 15 秒仍未结束，按持有的测试身份清理。跟踪中的 140 个进程实例均有终止证据。高负载 A 组 (local evidence archive)

高负载 C 组 2/20 正常退出。18 次中止主要发生在编辑框、设置、桌宠窗口或可信状态就绪之前。一次在可见的本应用托盘图标上完成点击后仍未出现菜单。观测到两个有身份的 WebView2 后代在一次诊断退出的观察窗末仍保持运行，后续精确身份检查均已退出。该批的旧 P7 专项在托盘之前的桌宠认证处超时，能确认的旧版完整回归仍是此前的七项通过。高负载 C 组 (local evidence archive) · 高负载 P7 专项 (local evidence archive) · [生命周期](LIFECYCLE.md)

## 构建

Windows x64 0.2.1 测试 ZIP 的 SHA-256 为 `adb1edce4b9210b9b0a56f6c3cc7f528cc6c6c45d2ea5de72f735dab42a4837a`。在 Windows 中文工作目录解压，73 个载荷文件逐项核验通过。主程序 PE `0x8664`、GUI 子系统 2，SHA-256 `c36d780629d748f998547aba64fe78b2927a2a99cceab830f4d471925ea60c58`。PE 检查 (local evidence archive)

## 测量与安全

[性能采样方法](PERFORMANCE.md)定义启动、CPU、工作集、私有驻留与提交内存。A/B/C 分别取得真实窗口可见及隐藏各一分钟的资源数据，另取得 C 组一小时后台样本。可见、隐藏和交互区间分开。各组启动已分别统计 WebView 配置及工作负载就绪时间。四条 RustSec 未维护记录的最短引入路径在依赖证据 (local evidence archive)。M1 已验证四条记录均不进入 Windows AMD64 Release 树，M1.1 重新解析相同 Windows AMD64 Release 树确认仍为 0 个入树。目前不为清除目标平台以外的警告改变现有依赖选择。测试机只有一个现有登录会话，保留自定义 200% 设置。

## 当前回归

最新 Windows Rust 格式、Clippy 和 13 项测试通过，0 失败、0 跳过。初次 Job 用例错误地把非零退出码作为必要条件。复验改用内核成员查询、真实握手、在阻塞夹具 20 秒上限内强制关闭、3 秒内终止且无分片作为证据。桌宠 98 及桥接 93 自检均退出 0。Mac TypeScript、ESLint、Vitest 11 项及 Chromium 5 组通过。Rust 实测 (local evidence archive) · [原生预览说明](PREVIEW.md)

Windows 原 Python 全套 554 通过，0 失败，0 跳过。已知漏洞扫描中 npm 与 Windows AMD64 Rust 各 0 条。四项 Rust 未维护记录为目标树以外的锁定条目。旧测试 (local evidence archive) · 前端 (local evidence archive) · 安全复核 (local evidence archive)

## 长时间测试

隔夜 C 组采到 40 个完整分钟，随后桌宠收到桥接退出请求，原进程退出且同一宿主启动了新实例。该轮未达到 60 分钟，未进入交互计时。12 月 3 日已采满 60 分钟，通过后台专项并确认仍为原桌宠。随后衔接的首次交互未通过显隐断言，独立试次完成一轮，第二轮定位桌宠按钮时仍处于聊天页。增加页面状态校验后，短测 144.930 秒完成 4 轮并正常退出。较长试次完成 41 轮和 8 次桌宠重连，共采样 1517.294 秒。第 42 轮切主题时画面位于基础组件页，未达到 30 分钟。加入主题选中断言的另一试次完成 28 轮，第 29 轮卡在设置页内的桌宠控件滚动定位。独立 20 轮窗口、正常退出矩阵和旧 P7 GUI 不合并到待机结果。[长测状态](STABILITY.md) · 一轮交互及失败证据 (local evidence archive) · 4 轮短测 (local evidence archive) · 41 轮试次 (local evidence archive) · 28 轮试次 (local evidence archive) · 27 轮和主题失败 (local evidence archive)

## 保留的交互边界

0.2.1 的设置页重新挂载时会丢失本页的桌宠显示状态，已经启动的 C# 进程仍继续运行。验收在再次进入设置后通过现有「启动桌宠」动作重新读取可信状态，并断言 HWND 与之前相同。后续可由设置页直接查询已运行桌宠，或把状态交给跨页面状态层。此次复跑未改变 0.2.1 的运行行为。

## M2 接续建议

以上阻塞结束后，优先抽离 `provider_worker.py` 的 QObject 信号适配层，保留 `deepseek_provider.py` 的请求与流逻辑、`chat_session.py` 的取消语义、`conversation_store.py` 的会话模型。协议先固定请求 ID、顺序、停止、错误及退出竞态契约，用合成夹具做同一契约下的双端测试。档案访问、真实模型调用与常驻服务的启动策略仍是 M2 范围。
