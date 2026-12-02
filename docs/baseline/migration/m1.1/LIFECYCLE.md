# M1.1 进程生命周期

- 主程序持有唯一退出门闩。进入退出后取消 Python 的已保留工作并在同一请求锁拒绝新请求。桌宠动作经过会话锁后再次检查退出门闩。关闭顺序为收起窗口、取消本次 Python、等待桌宠现有 v1 关闭，再销毁本应用 WebView 窗口并退出。
- Rust 从已固定的包路径启动冻结 Python 和原 WinForms 桌宠。每个直接持有的组件分配进独立、匿名且不继承的 Job。Job 在启动后、请求或令牌通过 stdin 之前，通过原始进程句柄分配。分配失败只回收本次启动的子进程。正常路径仍等候句柄退出，宿主崩溃时依靠进程持有的最后一个 Job 句柄关闭。分配不是原子的，启动和分配指令之间的异常终止需作为剩余边界记录。稳定工具链的标准进程库没有稳定的创建属性封装。
- WebView2 由本应用的控制器和数据目录管理。测试只记录实际新建、同属本应用的进程及其退出，不给 WebView2 附加应用 Job，也不按进程名称清理。
- Windows 验收保留已观察到的真实进程句柄。每条记录含 PID、父 PID、进程名、组件类别、创建与终止 FILETIME、退出状态及距退出请求的时长。等待对象判定存活，可区分“仍持有已退出进程的句柄”。子树只接受派生时间与已拥有父身份一致的成员。快于 100 ms 的进程仍可能发生在两次枚举之间，矩阵应校验预期组件是否都被观察到。
- 原 M1 残留仅记录数量，原试次的身份无法补建。后续以本轮具体进程身份和时间戳划分正常关闭延迟及实际残留。

[Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) · [Rust Windows CommandExt](https://doc.rust-lang.org/std/os/windows/process/trait.CommandExt.html)
