# 奶蛙预览包 · 2026-11-22 · 第 2 批

本批内容：C# 气泡事件接入（无界面变化）、旧 P4 界面统一新风格、
DeepSeek 价格事实与附件费用/预算/清除内容。

## 文件对照

| 包内文件 | 仓库来源 |
| --- | --- |
| `01-界面统一-浅色.png` / `深色.png` | `docs/baseline/p4/interfaces/interfaces-{light,dark}.png` |
| `02-附件与费用-浅色.png` / `深色.png` | `docs/baseline/p4/attachments/attachments-{light,dark}.png` |
| `03-气泡事件说明.txt` | `docs/baseline/p4/bubble-event/README.md` |
| `04-DeepSeek事实.txt` | `docs/DEEPSEEK_FACTS.md` |

## 说明

- 界面统一：屏幕识别预览、官网风险、语音模型、裁剪去了蓝紫玻璃，改为
  `bg` 平面圆角；截图遮罩保留直角选框；关于/消息框/托盘菜单跟随应用样式。
  官网浏览器壳是独立窗口，本批未改。
- 附件：芯片换行、预算默认 48k（设置可调 1k–200k）、提示行含
  “输入约 ¥Y（估算，以官方为准）”；详情有上下文重复计费说明与清除入口。
- 气泡事件：仅代码/测试，无视觉；真实 C# 管道联调未做。
- DeepSeek 信息由用户侧助手读取官方页面后提供，Claude 当前网络无法直接访问。
- 未包含虚拟机桌面、本机路径或个人信息；离屏渲染不替代屏幕像素验收。
