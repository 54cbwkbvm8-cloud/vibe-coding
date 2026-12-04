# 气泡字体缓存与 GDI 压力测试

日期：2026-11-19。环境：Windows 11 ARM64 虚拟机，x64 进程（模拟运行）。

## 发现的缺陷：桥接线程直接操作 WinForms

用 `tools/vm/bubble_probe.py` 连续发 `bubble.show` + `bubble.append` 时，第二次
`bubble.append` 会让管道以 `ERROR_BROKEN_PIPE` 断开。桌宠 `error.log`：

```text
System.InvalidOperationException: 对象当前正在其他地方使用
   在 System.Drawing.Image.get_Width()
   在 NaiwaDesktop.LayeredSurface.Update(...)
   在 NaiwaDesktop.BubbleWindow.RenderBubble()
   在 NaiwaDesktop.BubbleWindow.Follow()
   在 NaiwaDesktop.PetWindow.TickWithForeground(...)
   在 System.Windows.Forms.Timer.OnTick(...)
```

原因：`BridgeServer` 在独立的管道线程里直接调用 `PetWindow` 的 UI 方法，
与 UI 线程的 50 ms 跟随定时器同时访问气泡位图。

修复（`PetWindow.cs`、`Program.cs`）：

- `IPetHost` 的实现统一经 `UiPost`（BeginInvoke）、`UiRun`（同步 Invoke）或
  `UiCall`（有返回值）调度到 UI 线程；
- `capture.hide/restore` 必须同步完成后再 ack；
- 启动桥接线程前强制创建窗口句柄（`mainForm.Handle`），避免 Invoke 落空。

修复后 `bubble_probe.py` 的 3 次追加全部 ack，`--bridge-self-test` 81 条全过。

## 字体缓存

`BubbleWindow.LayoutContent` 原先每次布局都为正文、粗体、代码、标题创建新的
`Font` 对象，靠 GC finalizer 回收 GDI 句柄。

修复：

- 缓存 5 个 `Font`（正文/正文粗体/代码/代码粗体/标题），按需创建；
- 重写 `Dispose(bool)`，与 `CloseAndDispose` 一起释放字体、位图缓存、
  `LayeredSurface` 和右键菜单，重复调用安全。

## GDI / 句柄压力数据

采样工具 `tools/vm/measure_gui.ps1`（GetGuiResources + 进程工作集/句柄），
客户端 `tools/vm/stream_client.py`：每 250 ms 追加 5 个块（段落/标题/代码/列表/引用），
每 30 秒 hide + show 重置上限。

| 版本 | 时长 | append 次数 | GDI 起→止 | USER 起→止 | 工作集 起→止 | 进程句柄 起→止 |
| --- | --- | --- | --- | --- | --- | --- |
| 改前（无线程修复/缓存） | 120 s | 421 | 32→46（6 s 后恒为 46） | 32→41 | 359→458 MB | 691→898 |
| 改后 300 a | 300 s | 1066 | 46→46 | 45→41 | 429→487 MB | 925→903 |
| 改后 300 b | 300 s | 1072 | 46→46 | 44→41 | 398→499 MB | 929→901 |
| 改后 300 c | 300 s | 1063 | 46→46 | 44→41 | 394→442 MB | 927→905 |

- 改前改后的稳定 GDI 数量都是 46：字体句柄只占其中少数，缓存的主要收益是
  消除每次布局的分配与 finalizer 压力，而不是降低稳定句柄数。
- 没有任何一段出现 GDI/USER/句柄持续增长；工作集在前 2–3 分钟上升后进入平台
  （300 b 在 157 s 后稳定在 498.8 MB），第三段回落到 442 MB，属于 GC 波动。
- 前两段合计 10 分钟、共 2138 次追加；第三段把总压力延长到 15 分钟。

## 构建注意

`dotnet build -t:Rebuild` 在源码更新后曾出现“日志成功但 `_build` 时间未变”
的情况，清理 `源码\_build`、`obj`、`bin` 后重新构建才包含新参数。
提交前验证可执行文件应包含预期字符串（例如 `capture-watchdog-ms`），
不能只看构建退出码。

## 证据

- `no-font-cache/`：改前 120 秒（421 次追加）
- `font-cache-new-300a|b|c/`：改后 15 分钟压力
- `build-font-cache.log`：字体缓存版本的构建日志
- `docs/baseline/p2b/watchdog3/`：看门狗测试（见该目录 `summary.txt`）