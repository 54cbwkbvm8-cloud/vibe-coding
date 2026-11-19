# 融合项目进度

更新：2026-11-19。新会话从这里接手；以本文件与 `docs/DECISIONS.md` 为准。

## 真实基线（2026-11-19 13:20，虚拟机实测）

| 套件 | 命令 | 结果 | 证据 |
| --- | --- | --- | --- |
| Python 全套 | `.venv\Scripts\python.exe -m unittest discover -s tests -v` | **300 tests，0 失败 0 跳过** | `docs/baseline/p2b/baseline/python-tests.log` |
| 桌宠自检 | `奶蛙桌宠.exe --self-test` | **98 PASS，0 FAIL，RESULT PASS** | `docs/baseline/p2b/baseline/pet-self-test/self-test.txt` |
| 桥接自检 | `奶蛙桌宠.exe --bridge-self-test` | **81 PASS，0 FAIL，RESULT PASS** | `docs/baseline/p2b/baseline/bridge-self-test/bridge-self-test.txt` |
| C# 构建 | `dotnet build -c Release -t:Rebuild` | 0 退出码 | `docs/baseline/p2b/baseline/dotnet-build.log` |

运行入口：`tools/vm/run_all_tests.ps1`（构建 → 复制 exe → Python → `--self-test` → `--bridge-self-test` → `SUMMARY.txt`）。
同步入口：`tools/vm/sync-all.ps1`（Mac 工作树 → 虚拟机 `C:\Users\LOCAL_USER\work\merged`）。

说明：本次 Python 套件中两个 `test_pet_token_stdin` 用例**实际运行**（exe 在测试前已复制到
`pet-src\奶蛙桌宠.exe`），不再跳过。此前 P2a 日志的 2 个 skip 是“先跑测试后构建”的顺序造成的。

## P2b 阻塞项

| # | 任务 | 状态 | 证据 / 下一步 |
| --- | --- | --- | --- |
| 1 | 悬浮球用例竞态 | 已完成 | 根因：固定墙钟等待 Qt 动画（ARM64 模拟下动画时钟落后约 3 倍）。改为 `wait_until` 条件轮询。证据：`docs/baseline/p2b/race/README.md`；修复后单用例 30/30、全套 300 项 6/6 |
| 2 | `tools/run_all_tests.ps1` | 已完成（基线已用它跑通） | `tools/vm/run_all_tests.ps1`；0 失败 0 跳过时退出码 0 |
| 3 | 桥接自检 76→72 差异 | 已完成 | 实测 P2a 79、P2b 81，无断言消失，仅新增 2 条气泡断言；72 条旧日志是异常中止。见 `docs/baseline/p2b/bridge-diff.md` |
| 4 | 桥接待机性能 | 已完成 | 无客户端 7–9%、有客户端 5.6%、240s 长测 4.6%、无响应 0；与原版/P2a 同量级。见 `docs/baseline/p2b/perf/README.md` |
| 5 | 气泡字体缓存与 GDI 压力 | 已完成 | 修复桥接线程直接操作 WinForms（stream 断管根因）；缓存 5 个 Font 并释放；15 分钟压力 GDI 46、句柄稳定。见 `docs/baseline/p2b/gdi/README.md` |
| 6 | capture 看门狗自动化测试 | 已完成 | `--capture-watchdog-ms` 测试钩子；300 ms 超时 359 ms 触发、断线恢复、默认 10 秒均通过。见 `docs/baseline/p2b/watchdog3/README.md` |
| 7 | 气泡场景截图 | **部分完成**：离线渲染 5 张已看并修复 4 个排版问题；屏幕像素未验证 | `docs/baseline/p2b/bubbles/README.md`；屏幕抓取问题见 `SHOTS-BLOCKED.md` |
| 8 | capture.hide 对比图 | **未验证（屏幕抓取阻塞）** | `tools/vm/hide_compare.py` 已就绪，待显示恢复后运行 |
| 9 | 气泡 CPU 数据 | 已完成 | 气泡静止 9.58%、流式 18.71%（60 秒各一组）。见 `docs/baseline/p2b/cpu/README.md` |

## 防回归保护（第 5 项）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| 高频 show/append/hide 回归测试 | 已完成 | `app/tests/test_bridge_streaming.py`；60 轮 × 5 命令，校验无异常、进程存活、`bubble.query` 内容一致 |
| UI 线程静态检查 | 已完成 | `app/tests/test_bridge_ui_threading.py`；4 条规则含反面样例 |
| 全套结果 | 305 项 0 失败 0 跳过 | `docs/baseline/p2b/suite-new-tests/suite-01.txt` |

## 自动验收工具（第三步）

| 任务 | 状态 |
| --- | --- |
| `tools/vm/acceptance/` 一条命令复跑 | 已完成（9 项 pass；菜单/喂食未覆盖） | `docs/baseline/p2b/acceptance/README.md` |
| 屏幕视觉类验收 | 待抓取恢复 | 见该 README 的“待屏幕抓取恢复后验收”栏 |

## P3 设计规范与主题（第四步）

| 任务 | 状态 | 证据 |
| --- | --- | --- |
| DESIGN_SYSTEM.md + 令牌唯一源 + 对比度测试 | 已完成 | `docs/DESIGN_SYSTEM.md`、`ui/design/tokens.json`、`tools/gen_tokens.py`、`app/tests/test_design_tokens.py`（5 项） |
| 主题切换（浅/深/跟随系统） | 已完成（模块 + 测试；主窗口接入在 P4） | `ui/design/theme_manager.py`、`test_theme_manager.py`（4 项） |
| 窗口控制黑白单色 | 已完成（组件 + 预览） | `LineIconButton`、预览标题栏 |
| 图标与组件库 + 画廊 | 已完成 | `ui/design/components.py`、`gallery.py`、`previews/gallery-*.png` |
| 关键界面静态预览（18 界面 × 浅深 × 100/200%） | 已完成 | `docs/baseline/p3/previews/1x|2x`、4 张总览 |
| 透明度规则与可访问性测试 | 已完成 | `transparency/*.png`、`test_design_accessibility.py`（4 项） |
| 全套测试 | 318 项 0 失败 0 跳过 | `docs/baseline/p3/suite/suite-01.txt` |

## P3 收尾：圆角统一

- 参考图实测：窗口圆角 54 px（2x）= 27 pt；工具栏按钮为胶囊/圆形，半径 = 高度一半。
- 令牌：`window 27 / container 14 / control 16 / bubble 14 / checkbox 4 / scrollbar 4`。
- 证据：`docs/baseline/p3/previews/radius-before-after-{light,dark}.png`；
  测试 `test_radius_tokens.py`（5 项）、`test_corner_radius.py`（2 项，1x/2x）。
- 全套：**325 项 0 失败 0 跳过**（`docs/baseline/p3/suite-radius/suite-01.txt`）。
- 已知局限：圆角测量受抗锯齿影响，1x/2x 误差 2–3.5 px（方法误差，非形状不一致）。

## P4 计划（下一会话从这里继续）

1. **按界面的迁移顺序**（每迁移一个界面：提交代码 → 更新本文件 → 出浅/深 × 100/200 图并审阅）：
   搜题主窗口（会话列表 + 输入区）→ 设置 7 页 → 屏幕识别预览 → 区域截图遮罩 →
   同意弹窗 ×2 → 语音模型下载 → 个性化裁剪 → 官网浏览器壳 → 紧凑模式 → 托盘菜单。
2. 每个界面用 `ui/design/components.py` 与 `ThemeManager` 重做，保留原有信号/槽与
   业务逻辑；旧界面绑定的测试改写，功能覆盖不下降；窗口圆角用 `radius.window` 的
   路径裁剪 + 区域/命中测试，复测四边缩放。
3. P2 遗留（P4 结束前补齐，不依赖屏幕）：右键菜单置灰/可用的自动验证、拖文件喂食
   （一次性测试文件 → 回收站 + 饥饿值变化）。屏幕像素验收待虚拟机显示恢复或真机。
4. 每完成一个界面运行 `tools/vm/run_suite_n.ps1`，全绿才提交；长日志写文件。

## 最新全量结果

`docs/baseline/p3/suite/suite-01.txt`：**318 项 0 失败 0 跳过**（P2b 的 305 项 +
令牌 5 项 + 主题 4 项 + 可访问性 4 项）。桌宠构建与自检 98、桥接自检 81 通过
（`docs/baseline/p3/build/`）。

## 环境状态（2026-11-19 15:2x）

- 虚拟机显示链路不稳定：`prlctl capture` 在 15:00 后多次返回全黑，
  并出现 `PRL_ERR_IO_STOPPED`；重开 Parallels Desktop 后短暂恢复，
  随后又黑屏。`prlctl exec` 也间歇报 `PrlJob_GetResult: Invalid argument`。
- Windows 内部状态正常：`WinSta0\Default`、Session 1、DISM 分辨率 1800×1130、
  dwm/explorer 均在运行。
- 即使截图正常，桌宠与气泡（`UpdateLayeredWindow` 分层窗口）也不出现在
  `prlctl capture`、GDI(+CAPTUREBLT)、`PrintWindow` 的结果里；P2a 旧版同样。

## 下一步

1. 恢复虚拟机显示：在 Mac 上关闭并重新打开 `Windows 11.pvm` 窗口，
   再运行 `prlctl capture` 验证普通窗口可见。
2. 显示恢复后运行任务 7/8 的现成工具：
   `tools/vm/run_scenarios.ps1`、`tools/vm/hide_compare.py`。
3. 之后按第四步进入 P3；P3 的静态预览同样依赖截图，需先解决显示问题。