# P4 主窗口渲染证据

日期：2026-11-20。生产 `MainWindow` 离屏渲染，不是静态 mock。

## 文件

`1x/`、`2x/` 各 18 张（浅/深 × 9 状态）：

| 状态 | 内容 |
| --- | --- |
| `wide-empty` | 1000×720，空会话、侧栏常驻 |
| `wide-sessions` | 12 条会话、滚动、长标题省略、选中态 |
| `wide-long-answer` | 1000×900，用户气泡 + 助手长回答（代码块、表格、Unicode 公式、复制代码） |
| `wide-streaming` | 流式光标、发送变停止、输入禁用 |
| `wide-error` | 未配置 Key 的助手侧错误气泡、红色状态点 |
| `wide-image` | 截图缩略图提问、180×110 示例图 |
| `narrow-empty` | 680×700，侧栏收起、顶栏菜单按钮 |
| `narrow-overlay` | 680×700，侧栏覆盖层 + 遮罩 |
| `compact` | 460×150，只留顶栏 + 单行输入 |

## 方法

`tools/vm/render_main_window.py` 构造真实 `MainWindow` 与 `ConversationStore`，
加载 `msyh.ttc`，使用 `ui/design/window.py::render_window_preview` 在纯色衬底
（浅 #BFBFBF / 深 #3A3A3A）上合成 14 px 圆角外框；`QT_SCALE_FACTOR=1/2` 各跑一遍。
窗口、侧栏、顶栏、消息、输入都是生产控件。

## 看图后修掉

- 长标题 tooltip 在右上角留下黑框：移除标题 tooltip。
- 助手长回答气泡过窄、底部裁切：MarkdownView 按内容设最小宽度、文档高度加
  12 px 并在事件循环后重算。
- 代码“复制代码”是蓝色链接：改为气泡下方中性 `QToolButton`。
- 深色侧栏覆盖层透明、遮罩不可见：SidebarContent/Overlay 加
  `WA_StyledBackground`，遮罩改用 `rgba(0,0,0,102)`。
- 深色 2x + 320×180 示例图导致 Qt 离屏崩溃：示例图改为 180×110。
- 置顶调用在离屏环境失败时把状态写成“置顶失败”：改为只写 tooltip，状态保持
  “待机”。

## 未验证 / 后续

- C# 桌宠 `bubble.event` 未接入 Python 事件循环；“在主窗口查看”目前覆盖 Qt
  助手气泡。
- 真实屏幕像素、拖动/缩放、托盘菜单仍需真机或屏幕恢复后验收。
- 设置页仍是旧深色样式；主题开关控件随设置页迁移。

## 全量与遗留验收

- `suite-bubble/SUMMARY.txt`：Python 364 项 0 失败 0 跳过，桌宠 98 PASS，
  桥接 81 PASS，C# 构建 0，`RESULT=PASS`。
- `p2-leftovers/`：右键菜单 7 项在断开时全 0、连接时全 1；一次性文件拖入后
  回收站条目 1→2、饥饿 5→6、原文件消失，`RESULT=PASS`。
  运行 `tools/vm/run_p2_leftovers.ps1`。菜单只验证置灰/可用逻辑，不弹出右键。

## 2026-11-20 侧栏贴边与分隔线补全

- 侧栏背景改为全出血：`ui/chat/backdrop.py` 从窗口最左到分隔线、
  从最上到最下铺 surfaceAlt，左角 14 圆角，右侧直立；内容仍保持
  logo (24,24)、新对话/输入框 x=286 等原位置。
- 顶栏/输入区横线由 `ui/chat/chrome.py` 从分隔线连续画到窗口右边缘；
  三条线在交点相接。像素测试 `test_chat_shell_edges.py`（3 项）检查
  左/上/下无底色边、竖线全高连续、两条横线到右边、四角透明；
  窄侧栏浮层背景从顶到底铺满，遮罩也按窗口圆角裁剪。
- 底栏文案改为“API Key 仅保存在本机，\n使用 Windows 加密保存”，
  消除孤字“存”。
- 前后对比：compare-edge-light.png (local evidence archive)、
  compare-edge-dark.png (local evidence archive)；未修改图片在
  `edge-before/1x|2x/`。
- 全量：`suite-bubble/SUMMARY.txt`，Python **364**、桌宠 98、桥接 81。
- **气泡双层框已按用户决定移除**：MarkdownView frame/lineWidth 归零、viewport
  背景透明；外层气泡边框/内边距不变。前后对比 `compare-bubble-{light,dark}.png`，
  修改前 `bubble-before/1x|2x`；像素测试确认仅一层边框，文字位移 1px。
