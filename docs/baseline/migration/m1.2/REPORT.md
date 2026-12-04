# M1.2 验收记录

状态为 WIP。分支 `feat/modern-stack-migration`，M1.1 检查点 `4716f2b` 与回滚标签 `baseline/modern-stack-m0`（`5e0aea0`）保留。旧托盘 `f848a1a`、窗口 `7bf3dfa`、生命周期 `1ac67f7`、输入会话互斥 `d1921be` 都是当前分支祖先。

来宾独立运行、相同 ID 重连及 Windows 身份测试已运行。Mac 启动控制连接主动断开后，原来宾仍发布心跳并最终持久化结果。该次 0.2.1 原生运行通过实际 WebView2、焦点链、最大化/还原/缩放、模拟 Python 流及 C# 可信联动。它在整批最终关闭的断言之前结束，归为 UNVERIFIED。

来宾独立运行器下，旧 P7 试次通过组件启动、桌宠认证及 2 轮实际显隐。第 3 轮仍未找到 Explorer 溢出区内有效点击目标，未发送右键，分类为 UNVERIFIED。新版基线连续试次完成 3 轮，第 4 轮托盘已正常还原，在标题栏拖动发生失败。失败快照确认真实窗口可见、无最小化，且前景 HWND 是目标窗口，已经排除该轮的托盘恢复失败。拖动期间的目标命中仍需补证。

静态复核发现，0.2.1 的关闭门闩未覆盖部分自定义窗口设置与显隐事件。源代码已补齐这些入口。Windows AMD64 的格式、Clippy 与 14 项 Rust 测试通过，包含新门闩断言，以及真实冻结 Python 和 C# 桌宠 IPC。0.2.2 的初版与移除旧桌宠测试开关后的版本均已构建。新版 ZIP 已交付，并在 Windows 中文目录核对 73 个清单文件、52 个 AMD64 PE32+ 及桌宠 EXE 校验值。两版使用相同 Tauri 主程序，桌宠校验值不同。候选原生冒烟通过 WebView2、窗口状态、Python 流与 C# 桌宠显隐，最终托盘退出前未取得菜单项有效命中，整批 UNVERIFIED。正式封板与 M2 仍待完整验收决定。

候选连续窗口试次完成 8/20。第 9 轮合成 WinForms 编辑框未取得前景，程序已处于预期的被动隐藏状态。下一步被动唤出尚未触发，整批 UNVERIFIED。12 个已识别进程均已结束。当日旧 P7 另一次尝试在第 2 次快捷键未恢复时停止，尚未执行托盘循环。首个 30 分钟候选试次中断于第 5 轮，独立确认 Parallels 进程处于前景。候选 A/B/C 组分别有 19/20、20/20、20/20 次合法托盘退出，三个运行共确认 520 个建立身份的进程全部结束。B/C 使用来宾状态异步共享镜像。

候选包回执 (local evidence archive) · Windows AMD64 Rust (local evidence archive) · 候选原生事件 (local evidence archive) · 候选连续窗口 (local evidence archive) · 第二次快捷键失败 (local evidence archive) · 旧托盘事件 (local evidence archive) · 新版连续窗口事件 (local evidence archive) · [验收运行器](HARNESS.md) · [窗口状态](WINDOW_STATE.md) · [生命周期](LIFECYCLE.md) · [稳定性](STABILITY.md) · [安全](SECURITY.md)

原生 200% 被动模式截图 (local evidence archive) · [持续交互](STABILITY.md)

旧版 Python 完整套件 554 项，初轮通过 551 项、跳过 3 项。将独立旧桌宠夹具放入测试目录后，三项专项补验全部通过。桌宠 98 项、桥接 93 项均通过。

新版桌宠随包校验 (local evidence archive) · 随包 AMD64 回归 (local evidence archive) · 旧版 Windows 回归记录 (local evidence archive)


## 12 月 4 日补充证据

- 旧版连续托盘 30/30。每轮验证显隐、窗口、唯一图标，完整 P7 同批通过并正常关闭主程序与桌宠。另保留了此前未核实的图标定位和热键中断。
- 新版连续窗口专项从 8 轮增至 12 轮。第 13 轮中断于外部合成输入前置条件，留有窗口身份、子编辑框和前景证据。
- 0.2.2 连续交互 36 轮和 1,838.103 秒。最后退出的物理输入被 C# 桌宠覆盖，未发送退出点击，整批为 UNVERIFIED。故障及资源采样已收回，112 个已追踪进程均结束。
- A 组复测 20/20，B/C 组各有一批 20/20，旧 Python 与桌宠自检继续通过。最终包同时去掉 C# 测试路由及 Python 故障模式，已重新通过 Windows 中文路径、73 个载荷与 52 个 AMD64 PE 检查。最终包 14 项 AMD64 Rust 回归通过，原生行为按完整新包复测。

旧版 30 轮与完整 P7 GUI (local evidence archive) · [最终包校验](final-package.json) · 最终包 AMD64 回归 (local evidence archive)
