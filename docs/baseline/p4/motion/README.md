# P4 动效证据与完成矩阵

日期：2026-11-21。确定性帧由 `tools/vm/render_motion_frames.py` 渲染，
GIF 与接触印样由 Mac 上的 PIL 合成。动画令牌为
`instant 0 / fast 120 / base 180 / slow 260`，缓动 enter `(0.2,0,0,1)`、
exit `(0.3,0,1,1)`、standard `(0.4,0,0.2,1)`。

## 已做

| # | 动画 | 状态 | 证据 |
| --- | --- | --- | --- |
| 1 | 图标按钮悬停/焦点（颜色/焦点环 fast） | 已做 | `icon-hover.gif` |
| 2 | 开关滑块位移 fast | 已做 | `switch.gif` |
| 3 | 分段选中块滑动 base | 已做 | `segmented.gif` |
| 4 | 设置导航选中块滑动 base | 已做 | `settings-nav.gif` |
| 5 | 会话列表选中块滑动 base | 已做（代码，未单独 GIF） | 会话列表同款指示器 |
| 6 | 设置分页淡出 + 8px 上移 base | **未做**（快照版本有 2× 残影，已回退，不伪装为完成） | — |
| 7 | 侧栏浮层 150ms 滑入/滑出、减少动画 | 已做 | `sidebar-overlay.gif` |
| 8 | 窗口显示/隐藏透明度 slow | 已做（离屏 Qt 不支持窗口 opacity，未截帧） | — |
| 9 | 主题切换快照交叉淡化 | 已做 | `theme-fade.gif`（基帧合成） |
| 10 | Composer 行高缓动 fast | 已做 | `composer-height.gif` |
| 11 | 发送/停止图标交叉淡化 fast | 已做 | `send-stop.gif` |
| 12 | 鼠标滚轮平滑滚动 fast；高精度设备直接跟随 | 已做 | `smooth-scroll.gif` |
| 13 | 复制按钮显示勾 1.2s | 已做（代码） | — |
| 14 | 对话框淡入 base | 已做（仅 opacity，无缩放） | `dialog-fade.gif` |
| 15 | C# 气泡显示/隐藏 140ms 透明度 + 6px 位移 | 已做（代码） | 自检 98 PASS |
| 16 | 设置“界面动画”跟随系统/开/关 + 配置持久化 | 已做 | 设置截图、394 项测试 |

## 未做 / 部分

- QSS `QPushButton/QToolButton/QLineEdit/QComboBox` 的悬停/按下/焦点仍是即时切换；
  只有自绘图标按钮、开关、分段和列表指示器做了补间。
- 主窗口 ↔ 设置的整体切换、紧凑/展开高度、侧栏宽度收起（目前只有浮层滑入）。
- 消息出现淡入、三点思考、回到底部按钮、截图缩略图、会话增删/清空淡出、
  示例芯片依次淡入、下拉/菜单/工具提示、滑块/进度/状态点呼吸。
- 窗口级只淡入淡出，没有 0.98→1 缩放；对话框只淡入，没有 0.96→1 缩放。
- C# 气泡高度缓动和思考/聆听叠加层交叉淡化未做；只做显隐 alpha/位移。
- 真实 Windows 屏幕帧间隔、真机高刷未验证；下面的数据是离屏参考。

## 帧耗时（离屏参考）

`frame-timings.txt`：switch mean 0.20ms/p95 0.32、segmented 0.55/0.64、
settings-nav 17.10/19.11（1100×760 全窗 grab）。最坏 22.74ms。
ARM64 模拟 + 软件渲染，仅作参考；真实屏幕未测。

## 空闲 CPU

`../style-study/idle-cpu.txt`：动画版 20 秒 `IDLE_CPU_PERCENT=0.000`；
MotionService 在 `active_count==0` 时停止唯一 QTimer。旧实现没有常驻动画定时器。

## 测试

`app/tests/test_motion_service.py`：0/50/100 三帧、retarget 连续、500 次随机打断、
减少动画即时、finish_all 终态、令牌值、定时器停止。
全套：Python 394、桌宠 98、桥接 81、构建 0，`suite-final3` PASS。

## 自评（帧序列）

- 初版分段滑动时，滑块经过未选中文字，深色文字落在黑底上不可读；改为父控件
  统一绘制文字，滑块附近文字用反色。
- 初版列表指示器被旧行白底遮住，看起来像两个黑块；滑动期间邻近行不再自绘底色，
  只保留指示块。
- 设置分页初版截图被暗色 palette 污染（脚本创建 dark 窗口后未恢复 light app
  palette），已修复并重出帧。
- 页面淡出时新旧正文交叉可见，是快照叠加的正常现象；参考客户端也有交叉淡化，
  但后续若觉得“抖动”可改为先淡出再切换（会停顿一帧）。
