# C# 气泡事件接入（2026-11-22）

- `services/pet_bridge/listener.py`：后台线程连接命名管道、handshake、读取
  `bubble.event`；只把 `copy/close/show` 动作发到 Qt 事件循环，未知动作忽略，
  不携带气泡正文、路径或日志内容。
- `ApplicationController`：`show` → 打开主窗口会话视图；`copy` → 状态
  “已复制”；`close` → 关闭提示；连接状态写入状态栏；断开后由应用内气泡
  兜底。主窗口 `theme_applied` → `listener.resend_theme()`，若有上次
  `bubble.show` 的 blocks 则用新主题重发。
- 可打断/停止：`stop()` 关闭管道并 join；重连按 2 秒退避。
- 测试 `test_pet_bridge_listener.py` 3 项：动作派发/未知动作忽略、主题重发
  使用上次 blocks、首次连接失败后重连且状态正确、停止关闭管道。
- **未验证/未接线**：当前 Python 侧没有实际调用 `show_bubble` 的生产者
  （Qt 助手气泡独立显示）；listener 的 `show_bubble`/`resend_theme` 已实现并
  测试，待后续把 C# 快速对话内容接入时直接使用。真实 C# 管道联调本次未在
  屏幕像素层验证。
