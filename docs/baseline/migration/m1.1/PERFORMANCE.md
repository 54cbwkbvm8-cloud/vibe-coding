# M1.1 性能采样口径

Windows 用户会话运行实际 AMD64 程序。A 为 Tauri/WebView2，B 加一次 Python 模拟请求，C 另启动并验证原桌宠。A/B/C 必须分开统计。每次初始化新 WebView 配置的启动单列，后续复用该配置的启动单列，Windows 系统文件缓存未清空。旧版和新版的可交互时间应使用同一可访问输入操作，各自的组件就绪和业务就绪继续单列。

- Working Set 是驻留物理页，包含共享页。进程工作集相加可重复计入共享页。Private Working Set 来自 Windows EX2 计数，为进程私有驻留页。Private Bytes 与本调用的 Commit Size 对应同一每进程私有提交量。Shared Commit 单列，无法按进程相加后声称物理独占。EX2 未返回时保留空值。
- CPU 取两次同身份的进程 CPU 时间之差除以实际采样时长，折算单逻辑核心。整机 CPU 用 Windows 系统计数计算。记录窗口及桌宠可见性、线程、句柄和各进程身份。脚本定期采样的负载会进入整机 CPU。
- 创建进程至 HWND 可见和 WebView2 输入框可交互分别记录。Python 首帧、流完成以及桌宠认证单列。UI Automation 的轮询和辅助进程启动包含在时间上界中。启动时短暂存活的组件从进程追踪记录读取。
- Python 夹具结束请求后退出，B 的空闲内存读数不能代表 Python 工作期间或常驻模型资源。各次启动使用相同电脑和工作负载，仍要逐组报告中位数、范围、异常及运行边界。
- 本轮试验原始数据只有实际跑完后才能填入。M1 数据另见 [M1 口径和实测](../m1/PERFORMANCE.md)。

[Windows PROCESS_MEMORY_COUNTERS_EX2](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex2) · [Windows 工作集](https://learn.microsoft.com/en-us/windows/win32/procthread/process-working-set)


## 初轮冷配置实测

同一 Windows 交互会话、最新 0.2.1 ZIP、新建 WebView 配置。A/B 组每次均测得可交互状态。Explorer 通知区探针部分试次未找到本应用菜单，结束前按已持有的测试进程句柄清理。该批只能作为启动试测，正常退出与探针失败分开统计。

| 组 | 样本 | HWND 可见中位（秒） | 可交互中位（秒） | 正常退出 / 探针失败 |
| --- | ---: | ---: | ---: | ---: |
| A | 5 | 0.550（0.543–0.678） | 2.326（2.291–2.678） | 1 / 4 |
| B | 5 | 0.510（0.502–0.720） | 2.283（2.272–3.432） | 0 / 5 |

原始 A (local evidence archive) · 原始 B (local evidence archive)


## 12 月 3 日 · A 组 20 次启动

早期探针的通知区点击仍落在图标旧位置。20 次启动都显示了原生窗口和编辑框，均未走完正常托盘退出，随后由测试按所持有的进程句柄清理。以下数字描述启动，退出验收单列。

| WebView 配置 | 样本 | HWND 可见中位（秒） | 可交互中位（秒） |
| --- | ---: | ---: | ---: |
| fresh | 5 | 0.541（0.516–0.633） | 2.442（2.339–2.562） |
| reused | 15 | 0.517（0.463–0.681） | 2.439（2.286–2.623） |

20 次启动及图标坐标诊断 (local evidence archive)
