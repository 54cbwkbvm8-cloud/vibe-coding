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

- `suite-final2/SUMMARY.txt`：Python 360 项 0 失败 0 跳过，桌宠 98 PASS，
  桥接 81 PASS，C# 构建 0，`RESULT=PASS`。
- `p2-leftovers/`：右键菜单 7 项在断开时全 0、连接时全 1；一次性文件拖入后
  回收站条目 1→2、饥饿 5→6、原文件消失，`RESULT=PASS`。
  运行 `tools/vm/run_p2_leftovers.ps1`。菜单只验证置灰/可用逻辑，不弹出右键。
