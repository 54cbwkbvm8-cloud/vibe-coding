# M1.2 验收记录

状态为 WIP。分支 `feat/modern-stack-migration`，M1.1 检查点 `4716f2b` 与回滚标签 `baseline/modern-stack-m0`（`5e0aea0`）保留。旧托盘 `f848a1a`、窗口 `7bf3dfa`、生命周期 `1ac67f7`、输入会话互斥 `d1921be` 都是当前分支祖先。

来宾独立运行、相同 ID 重连及 Windows 身份测试已运行。Mac 启动控制连接主动断开后，原来宾仍发布心跳并最终持久化结果。该次 0.2.1 原生运行通过实际 WebView2、焦点链、最大化/还原/缩放、模拟 Python 流及 C# 可信联动。它在整批最终关闭的断言之前结束，归为 UNVERIFIED。

来宾独立运行器下，旧 P7 试次通过组件启动、桌宠认证及 2 轮实际显隐。第 3 轮仍未找到 Explorer 溢出区内有效点击目标，未发送右键，分类为 UNVERIFIED。新版基线连续试次完成 3 轮，第 4 轮托盘已正常还原，在标题栏拖动发生失败。失败快照确认真实窗口可见、无最小化，且前景 HWND 是目标窗口，已经排除该轮的托盘恢复失败。拖动期间的目标命中仍需补证。

静态复核发现，0.2.1 的关闭门闩未覆盖部分自定义窗口设置与显隐事件。源代码已补齐这些入口。Windows AMD64 的格式、Clippy 与 14 项 Rust 测试通过，包含新门闩断言，以及真实冻结 Python 和 C# 桌宠 IPC。0.2.2 已构建，73 个清单文件和 52 个 AMD64 PE32+ 已从 Windows 中文目录逐项核验。候选原生冒烟通过 WebView2、窗口状态、Python 流与 C# 桌宠显隐，最终托盘退出前未取得菜单项有效命中，整批 UNVERIFIED。正式封板、M2 和新增发布包均按最终证据判定。

候选包回执 (local evidence archive) · Windows AMD64 Rust (local evidence archive) · 候选原生事件 (local evidence archive) · 旧托盘事件 (local evidence archive) · 新版连续窗口事件 (local evidence archive) · [验收运行器](HARNESS.md) · [窗口状态](WINDOW_STATE.md) · [生命周期](LIFECYCLE.md) · [稳定性](STABILITY.md) · [安全](SECURITY.md)
