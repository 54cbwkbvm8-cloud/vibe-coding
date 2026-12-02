# 奶蛙的荣光 M1 原生桌面预览

这些画面来自 Windows 11 ARM64 虚拟机中的 Windows x64 Tauri 0.2.0。原生 WebView2 使用系统 200% 缩放（DPI 192）。截图来自合成配置下本应用的画面，裁切了系统窗框和桌面背景。动图保留实际显示的分片画面。

| 文件 | 画面 |
| --- | --- |
| `native-chat-light.png` | 浅色主界面，宽窗口 |
| `native-chat-dark.png` | 深色主界面，宽窗口 |
| `native-settings-light.png` | 浅色设置页，含主题、减少动画和 Windows 窗口选项 |
| `native-gallery-dark.png` | 深色基础组件验证页 |
| `native-chat-narrow.png` | 紧凑窗口，导航单行且合成消息按可用宽度折行 |
| `native-pet-status.png` | 设置页中的桌宠可信连接回执，显示「已验证身份 · 可见」 |
| `native-python-stream.gif` | 真实 Rust 启动 AMD64 Python 后的五帧流式显示 |

桌宠可信握手、显隐和气泡状态的证据见 M1 验收报告及 Rust 测试。桌宠实际气泡截图、窗口开关动画的逐帧预览和 Windows 原生 100% 对照仍缺证据。显示设置要求退出当前会话后才能从自定义 200% 切换，保留原会话和原缩放。
