# capture.hide 看门狗自动化测试

日期：2026-11-19。测试钩子：`--capture-watchdog-ms`（默认 10000，最小 100，仅用于测试）。
脚本：`tools/vm/run_watchdog.ps1` 编排，`tools/vm/watchdog_test.py` 执行协议侧。

## 场景与结果

| 场景 | 配置 | 结果 | 证据 |
| --- | --- | --- | --- |
| hide 后客户端保持连接 | 300 ms | **359 ms** 收到 `pet.error`，`payload.code=capture_watchdog`；桌宠窗口恢复可见 | `fast-timeout.json` |
| hide 后客户端断开 | 300 ms | 1.2 s 后窗口恢复可见；日志出现 `capture_restored_on_disconnect` | `fast-disconnect.json` |
| 默认超时 | 10000 ms | 10.03 s 触发；日志出现 `capture_watchdog` | `default-timeout.json` |

窗口可见数（`WinEnum` 枚举该 PID 的可见顶层窗口）：

```text
WINDOWS_BEFORE=1
WINDOWS_AFTER_TIMEOUT=1
WINDOWS_DISCONNECT_BEFORE=1
WINDOWS_AFTER_DISCONNECT=1
WINDOWS_DEFAULT_BEFORE=1
WINDOWS_DEFAULT_AFTER=1
```

`WINDOWS_AFTER_*` 为 1 表示桌宠窗口已恢复（hide 时该值为 0）。

## 说明

- 断线路径无法把 `pet.error` 送到已断开的客户端，因此以桌宠 `bridge.log` 的
  `capture_restored_on_disconnect` 和窗口恢复为准。
- 默认 10 秒场景中，客户端等待事件时超过协议的单帧读截止（10 s），服务端先发
  `pet.error`（`code=truncated_frame`）；同一时刻看门狗也触发，日志中的
  `capture_watchdog` 证明 10 秒超时路径生效。两个 10 秒常数在协议里本来就是重叠的，
  这里如实记录。
- 每条路径都在**独立进程**里测试，避免前一次 restore 把 `captureActive` 清掉
  导致后一次断线不再恢复。