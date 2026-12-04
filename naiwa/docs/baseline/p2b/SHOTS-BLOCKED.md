# 任务 7 / 8（气泡与 capture.hide 截图）当前阻塞

日期：2026-11-19。**状态：未验证（环境阻塞）**。

## 症状

- 桌宠进程窗口 `IsWindowVisible=True`，窗口矩形 85×153（scale=80），但
  `prlctl capture` 得到的画面里只有桌面壁纸，没有桌宠；气泡 `bubble.show`
  返回 ack 后同样看不到。
- 同一现象出现在 **P2a 旧版**（`cmp-p2a` 构建）上，不是本次改动引入。
- 桌宠 `--self-test` 的渲染断言与 `native-*.png` 都正常（有非透明像素），
  说明素材与绘制管线本身可用。
- 重启、冷启动虚拟机，以及重启 Parallels Desktop 之后，桌面截图恢复正常，
  但桌宠/气泡仍不出现在截图里。

## 已尝试的取证方式

| 方式 | 结果 |
| --- | --- |
| `prlctl capture`（Mac 侧，DWM 输出） | 有桌面、无桌宠/气泡；偶尔全黑（VM 显示 IO 停止，重开 Parallels 后恢复） |
| GDI `BitBlt` 屏幕截图，含 `CAPTUREBLT` | 有桌面，无分层窗口内容 |
| `PrintWindow` 对桌宠窗口（flag 0 / `PW_RENDERFULLCONTENT`=2） | 都返回 85×153 的纯灰位图，抓不到 `UpdateLayeredWindow` 内容 |
| `DwmRegisterThumbnail` + 宿主窗口 | 注册与更新均返回 `hr=0`，但宿主窗口用 `CopyFromScreen` 截图仍是全黑（GDI 拿不到 DWM 合成结果） |
| 计划任务 `/IT` 在交互桌面启动 | 同样不可见 |
| 窗口站检查 | `WinSta0\Default`，Session 1，与 explorer 相同 |
| 屏幕分辨率 / DWM | `DISPLAY1 1800×1130`，dwm 与 explorer 均在 Session 1 |

## 判断

在当前的虚拟机显示链路上，`UpdateLayeredWindow` 分层窗口没有被合成到可见输出或
可捕获的屏幕缓冲。Windows 内部的窗口状态正常（可见、有尺寸、事件可达），
所以桥接、看门狗、气泡命令本身都已通过协议层验证；缺的是像素级视觉证据。

## 工具已就绪（恢复后可直接复跑）

- `tools/vm/scenarios.py` + `run_scenarios.ps1`：上方/下方/贴边/缩放/超长/流式六个场景
- `tools/vm/hide_compare.py`：`capture.hide` 前后像素对比
- `tools/vm/menu_trigger.py` / `sleep_probe.py`：右键菜单与睡眠状态
- `tools/vm/shoot.py`：无第三方依赖的屏幕截图（已加 `CAPTUREBLT`）

## 建议

1. 在 Mac 的 Parallels 窗口里确认桌宠是否肉眼可见（用户侧一次确认即可，
   不需要手测清单）；
2. 若可见，说明是 `prlctl capture` 的输出链路问题，可改用 Windows 内
   `Windows.Graphics.Capture` 或让 Parallels 重新连接显示；
3. 若不可见，需要在真机复现一次，以判断是否为 ARM64 模拟下
   `UpdateLayeredWindow` 的兼容问题。

在拿到可见截图之前，任务 7 与 8 保持 **未验证**，不以文字描述替代截图。