# P3 静态预览与组件画廊

日期：2026-11-19。渲染方式：Qt 离屏（`QT_QPA_PLATFORM=offscreen`），
`widget.grab()` 输出 PNG；200% 通过 `QT_SCALE_FACTOR=2` 重新布局后渲染，
不是把 100% 图放大。中文显示需要显式 `QFontDatabase.addApplicationFont(msyh.ttc)`。

复跑：

```powershell
powershell -ExecutionPolicy Bypass -File tools\vm\run_previews.ps1
powershell -ExecutionPolicy Bypass -File tools\vm\run_gallery.ps1
```

## 文件

| 目录/文件 | 内容 |
| --- | --- |
| `1x/`、`2x/` | 18 个界面 × 浅/深 × 100%/200%（36 + 36 张） |
| `overview-light-1x.png` 等 4 张 | 按主题与缩放拼接的总览图 |
| `gallery-light.png`、`gallery-dark.png` | 组件画廊（全部组件与状态） |
| `transparency/transparency-light-desktop.png`、`-dark-desktop.png` | 20% 背景透明度示意 |

界面清单：搜题主窗口（左侧搜题/助手/快速对话会话列表）、设置 7 页（接入与模式、
快捷键、外观、识别与语音、个性化、桌宠、人设）、屏幕识别预览、区域截图遮罩、
两个同意弹窗（屏幕访问、发送到 DeepSeek）、语音模型下载、个性化裁剪、
官网浏览器壳、气泡浅/深、紧凑模式。

## Claude 审阅记录（看图后修复的问题）

1. 首轮所有中文都是方块 → 离屏平台没有字体库，显式加载 `msyh.ttc`/`msyhbd.ttc`。
2. 标题栏窗口控制用字符 `⇧□◉` 显示为方块 → 改为自绘 1.5px 线图标
   （紧凑/最小化/托盘/图钉），`LineIconButton`。
3. 卡片内文字垂直居中、上下大片空白 → 卡片与对话框内容顶部对齐并加 stretch。
4. 分段控件选中态没有样式 → 补 `role="segment":checked` 黑底白字。
5. 气泡预览背景为黑 → 加浅/深桌面底色，便于看圆角与尾巴。
6. 浅色背景与卡片区分太弱 → `bg` 调为 `#F2F2F2`、边框 `#D0D0D0`（对比度测试仍通过）。
7. 透明度示意图中文方块 → 同样显式加载字体。

## 局限

- 静态预览只展示设计与组件，不含真实业务逻辑；P4 才把现有界面迁移到这套组件。
- 200% 用 Qt 缩放重新布局，能发现截断问题，但不等于 Windows 真实 DPI 切换下的
  多显示器组合。
- 源码截图由离屏渲染产生，不依赖虚拟机屏幕抓取；与屏幕上的实际窗口布局可能有
  1–2px 差异。
- 气泡的最终样式以桌宠离线导出（`../p2b/bubbles/`）为准，预览里的气泡是同一色板
  的示意。