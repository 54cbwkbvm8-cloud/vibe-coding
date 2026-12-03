# M1.2 验收记录

状态为 WIP。分支 `feat/modern-stack-migration`，M1.1 检查点 `4716f2b` 与回滚标签 `baseline/modern-stack-m0`（`5e0aea0`）保留。旧托盘 `f848a1a`、窗口 `7bf3dfa`、生命周期 `1ac67f7`、输入会话互斥 `d1921be` 都是当前分支祖先。

来宾独立运行、相同 ID 重连及 Windows 身份测试已运行。Mac 启动控制连接主动断开后，原来宾仍发布心跳并最终持久化结果。该次 0.2.1 原生运行通过实际 WebView2、焦点链、最大化/还原/缩放、模拟 Python 流及 C# 可信联动。它在整批最终关闭的断言之前结束，归为 UNVERIFIED。

本阶段正在用独立运行器复核旧版托盘、新版连续窗口、退出与持续交互门槛。正式封板、M2 和新增发布包均按最终证据判定。

[验收运行器](HARNESS.md) · [窗口状态](WINDOW_STATE.md) · [生命周期](LIFECYCLE.md) · [稳定性](STABILITY.md) · [安全](SECURITY.md)
