# Windows 来宾验收运行器

每次使用新的 32 位小写十六进制运行 ID。Mac 命令 `tools/vm/guest_acceptance_mac.sh start <id> <suite>` 只提交启动；在控制端报错或断开后，用原 ID 执行 `status`。来宾中每个 ID 有独立源码快照、可查询进程身份、状态、约三秒心跳、详细本地日志和终态记录。带 PID 的提交回执来自 Windows 启动器，运行身份以状态中的实际 Python PID、创建 FILETIME 和 SessionId 为准。只有终态记录才能用于验收。可用 `collect` 复制最小证据，原始日志和截图保留在来宾的隔离目录。`stop` 核对来宾会话及运行身份，于探针检查点协作停止。心跳过期只作观测，PID 不存在或创建时间不符时显示中断，不伪造终态。


Windows 来宾先提交本地状态，再由独立后台线程同步结构化状态到项目共享目录，终态同时同步过滤后的事件文件。Mac 的 `status` 可以直接读镜像，不会启动来宾命令。镜像中断不会阻挡来宾执行。镜像心跳停止时使用 `live-status` 核验同一个 ID，主机镜像本身不认定 Windows 进程存活，也不将缺少终态文件的运行记为通过。`collect` 仍以 Windows 已落盘的终态为准。

在 0.2.2 持续交互第 5 轮，拖动前的前景 PID 10068 已由独立进程查询核实为 Parallels `prl_cc`。之前连续窗口第 9 轮的前景 PID 7532 已核实为 Explorer。这些证据说明两次探针中断时目标窗口未取得预期前景。记录不能推出具体哪条宿主命令触发焦点变化。

预检记录输入桌面、前景身份、已运行的目标窗口、弹出菜单、DPI、来宾 CPU、可用内存和磁盘。主机负载与 Parallels 连通状态从 Mac 同时记录。主机负载变化影响可比性，单独的高负载读数不足以推定失败根因。

运行器用用户会话级互斥序列化运行，旧版及新版真实 GUI 探针还使用 M1.1 的共同输入互斥。二者分别保护运行器生命周期及实际输入。重复 ID 保留第一次记录；拒绝结果不会覆盖已经存在的运行。验证阶段覆盖进程崩溃、有序停止、竞争启动和创建时间不符。[Windows 命名互斥](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createmutexw) · [进程时间](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes)

## 结果分级

- PASS。对应产品操作断言及完整结束证据齐备。
- PRODUCT_FAIL。需要同一产品状态或受控对照独立证明。自动化没有定位到控件时不使用此类。
- HARNESS_FAIL。控制器自身异常，或另有证据证实探针的定位、路由、处理错误。
- ENVIRONMENT_BLOCKED。有逐项预检或控制连接证据支持。Parallels 状态丢失并不决定来宾产品结果。
- UNVERIFIED。失败但根因还没有独立证明、中断、主动停止或缺少结束证据。

30 分钟检查按同一次交互试次计时。窗口验收要求 20 个不同轮次和 3 组固定种子组合。探针退出码和一条成功汇总无法替代持续与轮次证据。

断线重连及合成 Windows 集成证据 (local evidence archive)


遇到自有桌宠遮住图标或物理点击没有打开自有菜单时，探针可在核对 Explorer 进程、注册图标位置、精确无障碍名称与前景后，使用 Windows 上下文菜单快捷键。后续仍检查实际菜单 HWND、进程和按项文本。[Windows 键盘快捷键](https://support.microsoft.com/en-us/accessibility/windows/keyboard-shortcuts-in-windows) · [UI Automation 焦点说明](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.automationelement.setfocus?view=windowsdesktop-8.0)

最终 Windows 来宾会话与互斥证据 (local evidence archive)
