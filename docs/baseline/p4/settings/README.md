> 旧版证据：本目录是 P4 设置七页第一版，已被 `docs/baseline/p4/design-ab/` 的视觉返工版取代；保留用于前后对比。

# P4 设置七页渲染证据

日期：2026-11-20。生产 `SettingsPanel` 在真实 `MainWindow` 内离屏渲染。

## 文件

`1x/`、`2x/` 各 28 张：

- 7 页：`access`（接入与模式）、`hotkeys`（快捷键）、`appearance`（外观）、
  `recognition`（识别与语音）、`personalization`（个性化）、`pet`（桌宠）、
  `persona`（人设占位）。
- 每种：宽（1100×760，左侧导航）与窄（700×760，顶部页签）× 浅/深 × 100/200%。

`settings-connected/1x|2x/`：桌宠以 `--bridge` 运行时的桌宠页（宽/窄 × 浅/深 ×
100/200%），控件启用并显示实值。

## 方法

`tools/vm/render_settings.py`：创建 `MainWindow`，`load_api_settings(AppConfig(theme=...), None)`，
`show_settings_page()`，逐页选择后 `render_window_preview`（纯色衬底 + 14 圆角窗口）。
字体 `msyh.ttc`。宽屏使用左侧 7 项导航，窄屏使用顶部可滚动页签（阈值 860 逻辑像素）。

## 原有功能保持

设置值仍走 `SettingsPanel.values()/set_values()` 与 Controller 保存路径：热键事务
注册/冲突回滚、DPAPI Key、配置迁移、取消还原、需要重启提示均未改。主题新增
`AppConfig.theme`（light/dark/system），保存后即时应用并重启保持；取消/返回恢复
已保存主题。

桌宠页通过 `services/pet_settings.py` 的 `pet.query`/`pet.set` 读写；未连接时整页
置灰并给出原因，保留“重新连接”。`--bridge` 联调结果：scale 80→90、sound true→false、
volume 100→40、autohide true→false、click_chat true→false、double_click_actions
true→false、click_delay_ms 350→550，`RESULT=PASS`。开机自启写主程序启动项并移除
桌宠旧启动项。

## 看图后修掉

- 设置导航 C.List 的选中/文字在浅色下不可见：delegate 改用应用调色板判断模式。
- 设置底栏原来横跨整窗，导航无法铺满到底：底栏移入内容列，导航背景全高。
- 窄窗口仍显示左侧导航背景和竖线：窄于断点时隐藏导航背景，页签顶置。
- 复选框仍为圆形：自定义 `GlassCheckBox` 改用 `radius.checkbox=4`。
- 保存/返回/热键重置/组合框/滑块等点击目标不足 32：设置页 QSS 统一 min-height/
  min-width 32，数值框加减按钮 32×32。
- 主题切换原来只在保存后生效：选择即预览，取消恢复。
- 桌宠未连接时表单虽不可操作，但滑块柄、标签、组合框看起来仍像可用；
  改为 `textDisabled`/`border` 令牌绘制禁用态，并让滑块初始值
  （100/70/350 ms）与右侧数值一致。重渲染替换了 `1x|2x` 的 4 张桌宠页及两张总览。

## 验证

`suite-final4/SUMMARY.txt`：Python **376 项 0 失败 0 跳过**、桌宠自检
**98 PASS**、桥接自检 **81 PASS**、C# 构建退出码 0，`RESULT=PASS`。
Python 用例含 `test_settings_redesign.py`（9）与 `test_startup_entry.py`（3）。

## 未验证 / 后续

- 设置页的屏幕像素级缩放/拖拽在虚拟机不验证；100/200% 为离屏渲染。
- 桌宠页只有在桌宠以 `--bridge` 启动时可用；未连接的置灰状态是默认展示。
- 主题同步给 C# 桌宠气泡（`bubble.theme`）随 bubble.event 接入。
