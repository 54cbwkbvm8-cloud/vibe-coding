# 自动验收（不依赖屏幕抓取的部分）

日期：2026-11-19。一条命令复跑：

```powershell
powershell -ExecutionPolicy Bypass -File tools\vm\run_acceptance.ps1
```

输出：`docs/baseline/p2b/acceptance/results.json`（每项 `name/status/detail`）。
脚本：`tools/vm/acceptance/acceptance.py`，真实桌宠以 `--bridge --test-hooks` 启动，
用 SendInput 注入鼠标、用桥接事件与 `settings.ini` 判定。

## 已验收（本轮实跑，全部 pass）

| 项 | 证据 |
| --- | --- |
| 桌宠启动、窗口存在 | `pet_started`、`window_present`（窗口 85×153） |
| 单击桌宠发出 `pet.clicked` | `click_emits_event` |
| 双击判定时序（点击头部区域） | `double_click_timing`：120→141 ms 双击；200→219 ms 双击；300→328 ms 双击；349→360 ms 双击；351→359 ms 单击 |
| 拖动发出 `drag_started` + `drag_ended` | `drag_emits_events` |
| 设置读写（`pet.set` → `pet.query` → `settings.ini`，等 500 ms 防抖） | `settings_roundtrip`（scale 80→90，ini=90） |
| 断线后同 PID 重连 | `bridge_reconnect` |
| 单实例：第二个进程退出码 0，第一个存活 | `single_instance` |
| 右缘贴边单击不打开对话（不发 `pet.clicked`） | `edge_click_no_chat`（events 为空） |
| 客户端（Python 侧）退出后桌宠继续运行且窗口仍在 | `pet_survives_client_exit` |

时序说明：注入用 `SetCursorPos` + `mouse_event`，双点击间隔按两次 **按下** 的
单调时钟计算。虚拟机上每次点击有 10–40 ms 调度抖动，349/351 ms 两个边界点
各跑一次的结果与实际间隔并不完全对齐（349 轮实测 360 ms 被判双击，351 轮
实测 359 ms 被判单击）。可以稳定复现的是：≤300 ms 双击、≥351 ms 单击；
350 ms 边界的精确复现需要真机或更低的调度抖动，本环境不作为通过依据。

## 待屏幕抓取恢复后验收（不要与上面的已验收混淆）

| 项 | 需要的证据 |
| --- | --- |
| `thinking/listening/responding/error` 的视觉表现 | 屏幕帧或离线渲染（状态叠加）+ 帧差异 |
| 气泡跟随（拖动、行走、贴边、睡觉） | 屏幕帧序列 |
| 原功能动画观感（转手舞、大笑、举起/抛掷、舞群） | 屏幕帧序列 |
| `capture.hide` 后桌宠/气泡/6 只小奶蛙不在图内 | 像素级截图对比 |
| 睡眠时单击唤醒、6 只小奶蛙不触发对话 | 需要先能在屏幕上看到并命中 |

## 本轮未覆盖（如实）

- **右键菜单置灰/可用**：窗口可点击，但右键菜单在合成输入下没有稳定弹出，
  本轮没有跑通；保留为待办，不写成通过。
- **拖文件喂食**：需要构造 `WM_DROPFILES` 投递到桌宠窗口，本轮未实现；
  一次性测试文件与回收站/饥饿值断言尚未验证。
- 看门狗三条路径由独立脚本 `tools/vm/run_watchdog.ps1` 覆盖（300 ms 超时、
  断线恢复、默认 10 秒），结果见 `../watchdog3/README.md`；本轮未重复运行。
## 2026-11-20 补验（P4 期间，不依赖屏幕）

| 项 | 结果 | 证据 |
| --- | --- | --- |
| 右键菜单置灰/可用 | PASS：桥接未连接时 7 项全 `=0`，连接后全 `=1` | `docs/baseline/p4/p2-leftovers/menu-{disconnected,connected}.txt` |
| 拖文件喂食 | PASS：一次性文件被回收（Recycle 1→2）、饥饿 5→6、原文件不存在、`RESULT=PASS` | `docs/baseline/p4/p2-leftovers/drop-test.txt` |

方法：`tools/vm/run_p2_leftovers.ps1`。菜单用 `--menu-probe <file> 0|1` 测试钩子
直接调用 `SetBridgeConnected` 并导出 7 个桥接菜单项的启用状态；**不弹出右键菜单**，
因此只验证置灰/可用逻辑，不验证合成输入下的弹出行为。拖文件用扩展后的
`--drop-test`：`SHQueryRecycleBin` 前后计数、`settings.Hunger` 前后值、一次性
文件存在性；测试前备份并恢复 `%LOCALAPPDATA%\NaiwaDesktopPet\settings.ini`，
不改用户配置。
