# M1.1 原生预览

Windows 11 ARM64 虚拟机，AMD64 Tauri 0.2.1，实际系统 DPI 192（200%）。截图来自 12 月 3 日运行同一测试构建的 Windows 原生探针。窗口与两个 Sidecar 均有正向断言，本次最终托盘点击未打开菜单，独立退出矩阵另有记录。全部对话与桌宠测试状态来自本地合成夹具。

| 文件 | 界面 |
| --- | --- |
| native-chat-light.png | 浅色对话 |
| native-chat-dark.png | 深色对话 |
| native-settings-light.png | 浅色设置 |
| native-chat-narrow.png | 真实紧凑窗口 |
| native-gallery-dark.png | 深色基础组件 |
| native-passive.png | 被动唤出后设置界面，真实前景断言见原生日志 |
| native-pet-status.png | 原 C# 桌宠的可信连接状态 |
| native-python-stream.gif | 五个实际分片画面 |
| native-maximized.png | 原生最大化的真实画面 |
| native-restored.png | 从最大化还原后的真实画面 |
| native-dialog-dark.png | 实际 WebView2 对话框及暗色遮罩，Esc 退出通过 |

预览各张及五帧真实流由本轮实际程序采集并人工看图检查。本次采到气泡窗口并核实它属于原 C# 桌宠，透明气泡的真实像素未成功获取。窗口开关逐帧、真实 100%/125%/150% 对照仍待验证。当前 WIP 验收详情见仓库报告。
