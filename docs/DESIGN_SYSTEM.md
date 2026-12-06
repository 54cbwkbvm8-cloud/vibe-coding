# 设计系统

## M3 React 客户端

`desktop/naiwa/src/design/tokens.css` 定义新版客户端的语义令牌。`style.css` 将令牌映射到 Radix 共用界面、消息区域和窗口框架。Windows 标题栏继续调用原有原生命令。浅色以微暖白、低饱和灰分隔标题、会话和正文，深色用近黑底和较浅的控件背景。沿用本地奶蛙品牌图。

| 语义 | 令牌 | 浅色 | 深色 |
| --- | --- | --- | --- |
| 阅读区 | `app-canvas` | `#FAF9F7` | `#1B1A19` |
| 侧栏和标题栏 | `app-rail` | `#F1F0ED` | `#151514` |
| 编辑器、设置卡片和弹层 | `app-panel` | `#FFFFFF` | `#222120` |
| 输入辅助表面及代码背景 | `app-well` | `#F6F5F3` | `#242321` |
| 用户消息、选中项 | `app-active` | `#E5E3E0` | `#373634` |
| 正文及次要文字 | `app-text` / `app-muted` | `#232321` / `#5C5B57` | `#F3F2EE` / `#B7B5AE` |
| 分隔线和控件边缘 | `app-edge` | `#E3E1DD` | `#363533` |
| 主要操作和文字 | `app-primary` / `app-on-primary` | `#3F3E3A` / `#FFFFFF` | `#CDCBC4` / `#252422` |
| 键盘焦点 | `app-focus` | `#686761` | `#A8A69E` |
| 危险操作和报错 | `app-danger` / `app-danger-bg` | `#9E322B` / `#FCF2EF` | `#F2A8A1` / `#362725` |

普通文字和操作文字以 4.5:1 为下限，当前会话行及其对应的用户气泡以 7:1 为下限，焦点以 3:1 为下限。自动检查用 sRGB 相对亮度计算实际令牌。危险操作同时使用文字和图标。禁用控件仍保留可识别提示；尚未接入的 Compose 工具用不可激活的语义按钮提示。

- 窗口、卡片及弹层 12 px 圆角，常规控件 8 px，头像按用途采用圆形或圆角品牌底。常规控件 34 px，会话导航 40 px，分段控件至少 36 px，设置行至少 64 px，默认图标 17 px。
- 字体依次使用 Segoe UI Variable Text、Microsoft YaHei UI、PingFang SC 和系统字体。正文基准 14 px / 1.55，聊天正文行高 1.72，常用标题 22 px、设置说明 12 px，代码使用 Cascadia Mono / Consolas。Markdown 段落、公式及长代码由独立阅读样式控制。代码块和表格横向滚动限于各自区域。
- 内容阅读栏最高 760 px，应用侧栏宽 224 px，设置内容最高 720 px。660 px 以下使用按需弹出的会话抽屉及横向设置导航。对于短窗口，减少欢迎间距，输入高度不超过窗口高度的 30%。紧凑窗口的物理大小由现有 Rust 窗口策略设置。
- 按下缩放 0.98、控件反馈 120 ms、页面及消息过渡 140 ms，侧栏及分段滑块 190 ms。系统和应用减少动画均能关闭过渡。文档隐藏时暂停思考及状态动效。主题只更新 CSS Variables，避免对旧页面截图或叠加旧主题。打开菜单、工具提示、遮罩和对话框各有独立层级，普通对话框以内优先于侧栏、以外低于菜单和工具提示。
- 可见文本、选中态及可访问性名称分担状态反馈。分段组件使用单选语义，Radix 处理浮层焦点和 Esc。应用内的屏幕阅读器结构和键盘用例已列入回归，真实中文候选词和完整屏幕阅读器朗读属于后续验收。

### 组件入口

`components/ui/controls.tsx` 提供 Button、IconButton、Toggle、Switch、Checkbox、RadioGroup、Input、Textarea、SearchInput、Avatar 与 Badge。业务页面使用同一按钮变体和焦点样式。`surfaces.tsx` 提供 Slider、Select、SegmentedControl、Tabs、ScrollArea、Dialog、AlertDialog、Popover、DropdownMenu、ContextMenu、Tooltip、ModalScrim。`status.tsx` 提供 StatusIndicator、Progress、LoadingIndicator、EmptyState、ErrorState、Skeleton、ConnectionStatus 和 Toast。

`components/layout.tsx` 提供 AppSidebar、WindowTitleBar、NavigationItem、SettingsNavigation、SettingsSection、SettingsRow、Divider、Card。`chat.tsx` 提供 ChatMessage、UserMessage、AssistantMessage、Composer、AttachmentChip、ScreenshotPreview、ThinkingIndicator、StreamingIndicator、StopGeneratingButton、ScrollToBottom 和 MessageActions。`markdown.tsx` 提供 MarkdownRenderer、CodeBlock 和 MathBlock。

组件验证页由 Vite 开发模式或独立验收编译启用。应用启动从浏览器存储读出外观选项，先设定主题再挂载 React。存储项只包含主题和减少动画偏好。实际消息、模型凭据及账户数据沿用 M2 边界。视觉回归方法及证据见 [M3 验收](baseline/migration/m3/REPORT.md)。

M4 保留同一组令牌和组件。会话列表新增重命名、搜索和删除，删除与清空有明确确认。附件状态用文字和图标共同表达，预览为纯文本，不使用 HTML。光栅头像使用同一圆形裁剪预览，设置和侧栏沿用现有 Avatar 大小。浏览器样例及原生证据区分记录。

---

# 旧版设计规范（P4 返工版）

黑白灰、分层、可点击；视觉方向参考 Claude / Codex 桌面客户端的留白与
Composer 结构，但不复制品牌、图标、文案或品牌色。唯一数据源是
`app/src/ai_quiz_overlay/ui/design/tokens.json`；`theme.py` 与
`BubbleColors.generated.cs` 由 `tools/gen_tokens.py` 生成。参考测量见
`docs/STYLE_REFERENCE.md`。

## 1. 三层表面与柔和控件（微暖中性灰）

| 层 / 令牌 | 浅色 | 深色 | 用途 |
| --- | --- | --- | --- |
| L0 `bg` | `#ECEAE6` | `#0F0E0D` | 窗口、页面底、底栏 |
| L1 `surface` | `#F9F7F3` | `#191817` | 卡片、侧栏、Composer、导航 |
| L2 `surfaceAlt` | `#FFFFFF` | `#232120` | 未选中行、分段轨道 |
| 井 `well` | `#F3F1ED` | `#151413` | 代码块、提示条、缩略图底 |
| 控件 `control` | `#EFEDE9` | `#201F1E` | 按钮/图标按钮/导航项/行/芯片 |
| 悬停 `controlHover` | `#EBE9E5` | `#232221` | 比默认强约 2% |
| 按下 `controlPressed` | `#E6E4E0` | `#262524` | 比悬停再强一档 |
| 控件边 `controlBorder` | `#EDEBE7` | `#242322` | 静止 1px 边（1.11:1） |
| 悬停边 `controlBorderHover` | `#E8E6E2` | `#272625` | 悬停/焦点边 |
| 输入 `field` | `#F6F4F0` | `#1B1A19` | 输入框、下拉、Composer |
| 选中 `accent` | `#C7C4BE` | `#383634` | 选中/开关开启（比页面暗 11.6%） |
| 主操作 `accentStrong` | `#B2AFA9` | `#4A4948` | 主按钮/发送（暗 18.3%） |
| 反色文字 `accentText` | `#201F1E` | `#F4F1EB` | 选中/主操作上的文字 |
| 焦点 `focus` | `#878480` | `#B8B5B0` | 2px 环，仅键盘焦点 |
| 边 `border` / `borderSubtle` | `#DBD7D0` / `#E7E3DC` | `#35312D` / `#282521` | 卡片边、行分隔 |

- 控件填充与表面同色相：OKLCH 色相差 ≤3°、彩度差 ≤0.005；测试对三档全部
  强制。填充/表面对比度 1.02–1.15；静止描边 1.08–1.15，任何静态描边不得
  超过 1.2。
- L0→L1→L2 亮度单调，相邻至少 6 个 sRGB 亮度级；文字 `textMuted` 对表面
  ≥4.5:1；`textDisabled` 在 L1/L2 仍 ≥4.5:1。
- 卡片只用“填充差 + 1px 边”；阴影只给菜单、对话框、工具提示、侧栏浮层。

## 2. 强调强度与状态

- 三档完整令牌：`轻` / `更轻` / `极淡`，存在
  `tokens.json → controlEmphasis.presets`，并生成到
  `theme.EMPHASIS`；`ThemeManager.set_emphasis(name)` 即时切换，三档都保留。
- 默认 **更轻**：极淡在页面底色上次要按钮/分段轨道形状几乎消失；更轻是
  “文字全部清晰且仍能看出形状”的最淡一档。数值见
  `docs/baseline/p4/color-review-v2/README.md`。
- 选中/主操作不使用黑色：浅色选中为暖灰（比页面暗 10–16%），主操作
  18–22%；深色为亮 10–14% / 18–22%；文字对比 ≥7。开关关闭为浅灰轨道 +
  描边 + 浅色滑块（不是黑色圆点）；开启为柔和轨道、白色滑块与对勾。
- 分段：淡轨道 + 浅色卡面作为选中块 + 淡边；未选中文字仍 ≥4.5。
- 输入框/Composer：填充接近卡片，用 1px 淡边和圆角区分；悬停边框略强，
  按下再强一档但**不压暗填充**（否则会与页面底色重合）；焦点 1px 强边 +
  2px 柔环，环只在键盘焦点出现。
- 文字 ≥4.5、图标 ≥3、选中文字 ≥7；三档六状态均测试。
- 尺寸：行 40、行距 6、图标 16–18；图标按钮/按钮 32–36；“清空”24；
  分段 36，所在行最小 60，与分隔线不重叠。

## 3. 圆角

- 唯一基础令牌 `radius.base=14`；小元素 `min(base, 较短边 // 2)`：
  16px 复选框/单选 8、24px 开关轨道 12、10px 滚动条 5、8px 进度 4。
- 嵌套 `inner = max(0, outer - padding)`；分段 14−3=11，数值框按钮 10。
- 截图选框直角；桌宠 GDI 菜单不纳入。

## 4. 文字与字体

- 中文 `Microsoft YaHei UI`；拉丁/数字优先 `Segoe UI Variable Text`，回退
  `Microsoft YaHei UI`/`Segoe UI`；代码 `Cascadia Mono` → `Consolas`。
  虚拟机实测三者均可用。
- 页面标题 22/600/30；页面说明 12/400/18；分组 14/600/22；行 14/500/22；
  正文/说明 12/400/18；消息 14/400/24（中文行高约 1.6）。
- 说明永远不大于所属行标题，不使用衬线字体。

## 5. 间距与版式

- 8 px 栅格；页面外边距 32；内容列最大 720（设置）/760（对话）。
- 设置内容列在导航右侧剩余空间居中；对话内容列在窗口内容区居中。
- 卡片内边距 20；卡片间距 16；卡片内行高 ≥56、行间 1px。
- 设置：导航 240 px，**从窗口最顶边铺到最底边**；顶栏只在内容列上方，
  显示页面标题与窗口控制；底栏从导航分隔线铺到窗口右/下边，背景 L0，
  只有顶部 1px 线。窄于 860 px 导航收成顶部页签。
- 主窗口：侧栏 260 px 全高；顶栏在内容列上方；消息列 760、Composer 760。

## 6. 组件

- **Composer**：`field` 大圆角卡片（14）+ 1px `controlBorder`；顶部截图/附件、
  多行无边框文本区、底部工具栏（左截图/麦克风/附件，右发送/停止）；提示在
  卡片外。悬停/按下/键盘焦点用补间，焦点环只在键盘焦点出现。
- **消息**：助手为左 28px 头像 + 无外框正文流；用户为右对齐暖灰强调气泡
  （`accentStrong` + `accentText`，最大约 78% 列宽，不是黑色）；错误/系统
  保留 L1 提示气泡。
- **代码块**：独立卡片，顶部“语言 + 复制”，主体 `well` + Cascadia Mono 12；
  不再把复制按钮放在整条消息底部。
- **空会话**：品牌 logo + 24/600 问候 + 3 个 L2 圆角示例芯片；点击只填入
  Composer，不发送；来源不同示例不同。
- **提示条**：卡片内长提示为无边框 `well` 块 + info 图标；页面级提示保留
  1px 边提示条。
- **分段**：圆角轨道 + 3px 内边距 + 11px 圆角滑块，无内部直角分隔。
- **头像**：我的默认线性人物图标，奶蛙默认标题栏 logo（跟随个性化 logo）；
  设置 → 个性化 → 头像可为两者分别选择图片（复用裁剪与安全重编码）或恢复
  默认。消息与状态卡 28px，另支持 36px；1x/2x/3x 三档、圆形遮罩、无方角/
  黑边；空状态大 logo 仍跟随标题 logo。
- **附件芯片**：Composer 顶部，`control` + 1px `controlBorder` + 10px 内层
  圆角；类型徽标/截断文件名/大小/状态/×；解析失败用 danger 边；点击查看详情。
- **拖放提示**：整窗圆角淡入层，`surface` 半透明底 + 文案，不拦截鼠标；
  紧凑/快捷对话模式不启用。
- **滚动条**：10px 宽、透明轨道、半径 5 的自绘手柄。
- **菜单/工具提示/弹层/对话框**：L1 + 1px 边 + 14px 圆角 + 一档阴影。

## 7. 主窗口

- 侧栏背景全出血，左角 14；顶栏/输入区横线从分隔线连续到右边缘。
- 会话行 40 + 6 间距，未选中 `control` + 1px `controlBorder`，选中暖灰
  `accent`（比页面暗 10–16%）+ 深色文字；清空/人设/设置入口静止有轮廓；
  顶栏图标 32；状态卡 L1。
- 空状态、消息列、Composer 共享 760 最大宽度；Composer 贴底、居中。
- 侧栏浮层从左侧 150ms 滑入，关闭由遮罩点击滑出；尊重减少动画设置。

## 8. 设置页

- 全高导航（240）+ 内容列；顶部大标题“设置”；导航项带线性图标、56 行高、
  1px 边、选中反色。
- 顶栏只在内容列：页面标题 + “设置”状态 + 窗口控制。
- 卡片内 1px 行分隔；控件固定宽度/右对齐；底部返回/保存固定。
- 桌宠未连接整页置灰只降对比度，提示条说明原因。

## 9. 验证

- `test_surface_system.py`：三档的填充/描边上下限、OKLCH 色相/彩度、选中与
  主操作的亮度区间、文字/图标/焦点对比度、组件与卡片圆角。
- `test_animated_inputs.py`：QLineEdit/QComboBox/QPlainTextEdit 的悬停/焦点
  补间帧、键盘焦点环、鼠标焦点无环、三档切换。
- `test_rendered_corners.py`：全部预览交互控件外角（淡边与背景接近时以
  外部底色判定，避免把已倒角误判为直角）。
- `test_corner_radius.py`：窗口/卡片/按钮/输入/列表选中；列表内部色改为读取
  `accent`，不再写死黑色。
- `test_chat_shell_edges.py`：侧栏贴边、分隔线、四角。
- `test_main_window_sessions.py`：Composer、空状态芯片、代码头、设置全高导航。
- 证据：`docs/baseline/p4/color-review-v2/`（三档对比、Composer 五态、状态
  矩阵 1x/2x、区域裁图）。

## 10. 动效补充（2026-11-22）

- 消息进入 120ms opacity 0→1 + 6px 下移，结束后移除 opacity effect。
- 三点思考 60ms 相位，只在可见时运行；首块到达即移除。
- 回到底部按钮淡入 + 6px 上移，滚到底立即隐藏。
- 对话框 0.96→1 缩放 + 淡入。
- 主窗口 ↔ 设置、设置分页使用单快照交叉淡化：可打断，结束即销毁，
  不在页面上保留第二层快照。
- 附件芯片依次淡入（40ms 错峰）。
- 令牌仍为 `instant 0 / fast 120 / base 180 / slow 260`；减少动画时全部即时。
- 仍未做：窗口 0.98 缩放、紧凑/侧栏宽度、会话增删/清空、截图缩略图、
  下拉/菜单/工具提示、滑块/进度/状态点呼吸、C# 气泡高度/状态叠加层。

## M1 React 组件入口

- `desktop/naiwa/src/design/theme.ts` 读取原设计令牌，暴露浅色、深色、跟随系统和减少动画。共享 CSS 映射统一表面、控件、焦点、层级与缓动。
- `src/components/ui` 提供 Button、IconButton、Input、Textarea、Switch、Select、Slider、Dialog、Tooltip、DropdownMenu、Tabs、Avatar、Badge 和 ScrollArea。ChatBubble 与 Composer 位于独立组合组件中。基础组件页覆盖主要状态与弹层键盘路径。
- Motion 页面淡化为 140ms，减少动画时立即结束。按压缩放仍为 0.98，松开过渡 120ms。现有 Qt 对比度和交互约束继续有效。M1 的浏览器 DPR 与 Windows 原生缩放分开计量。

M4.1 的隐私设置将暂停保存、恢复会话和清除历史分行，清除使用独立确认。附件详情在原令牌和控件中说明图片范围并提供受限重试。
