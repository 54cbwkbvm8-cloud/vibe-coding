# P4 旧界面统一新风格（2026-11-22）

本批把仍使用旧 `APP_STYLE`/玻璃背景的界面迁到新令牌与 QSS：

| 界面 | 处理 | 证据 |
| --- | --- | --- |
| 屏幕识别预览 | 去掉玻璃渲染，改为 `bg` 圆角平面 + 新 QSS；缩略图/提示词用 `well`/`field`；麦克风按钮改 token 圆钮 | `light/screen-recognition.png` |
| 截图遮罩 | 遮罩仍全屏变暗、选框保持直角；尺寸标签/按钮/确定键改用深色 token，去掉金色 | `light/screenshot-overlay.png` |
| 官网风险同意 | 平面 `bg` + `surface` 分组卡 + 新标题/正文；链接改 `text` 色；倒计时/确认仍保留 | `light/official-risk.png` |
| 语音模型下载 | 平面 `bg` + 新 QSS；来源卡/按钮统一圆角与灰阶 | `light/voice-model.png` |
| 个性化裁剪 | 对话框新 QSS；裁剪画布改深色 token（不再蓝紫玻璃） | `light/image-crop.png` |
| 关于/消息框/托盘菜单 | 主窗口主题切换时同时设置 `QApplication` 样式表，QMessageBox/QMenu 跟随新令牌 | 代码 |
| 附件同意 | 已在附件步骤使用新 `Dialog` | `../attachments/consent-light.png` |

- 浅/深两套总览：`interfaces-{light,dark}.png`；单张在 `light/`、`dark/`。
- 新增 `design/flat.py` 统一无边框对话框平面绘制；`build_palette` 补 Link/
  LinkVisited 为文字色，消除默认蓝色链接。
- 迁移后 `test_glass_ui`、`test_assistant_ui`、`test_main_window_sessions`、
  `test_settings_redesign`、`test_official_web`、`test_screenshot_geometry`
  共 127 项通过。

未覆盖：官网浏览器壳是独立进程/窗口，本批未改；真实屏幕上的托盘菜单和
QMessageBox 未截图；离屏渲染不等于屏幕像素验收。
