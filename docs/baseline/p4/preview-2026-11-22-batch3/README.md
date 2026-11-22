# 奶蛙预览包 · 2026-11-22 · 第 3 批

本批：细节修复（设置分段/底栏、附件芯片、对话框、用户气泡）+ 动画批次。

## 文件对照

| 包内文件 | 仓库来源 |
| --- | --- |
| `01-设置分段与底栏-*.png` | `docs/baseline/p4/detail-fixes/settings/settings-wide-appearance-*.png` |
| `02-附件芯片-*.png` | `docs/baseline/p4/detail-fixes/attachments/{light,dark}/composer-*.png` |
| `03-对话框遮罩-*.png` | `docs/baseline/p4/detail-fixes/dialogs-*.png` |
| `04-用户气泡-*.png` | `docs/baseline/p4/detail-fixes/main/wide-sessions-*.png` |
| `gifs/*.gif` | `docs/baseline/p4/motion/extra/`、`extra2/` |

## 说明

- 分段轨道 36px、行 60、垂直居中，轨道之间与分隔线留空；底栏“返回”现在
  是可见的淡灰按钮。
- 附件芯片 46px、文件名 12px、大小/状态第二行，错误态中性边框 + “!”，
  不再使用红棕彩色；费用行保留。
- 对话框为无边框圆角 L1 表面，标题 16/600、正文 13/400，预览含合成遮罩/
  轻阴影；用户气泡与选中态同色。
- 动画新增：窗口 0.98 缩放、截图缩略图淡入、状态点呼吸、对话框遮罩淡入。
  仍未做：紧凑/侧栏宽度、会话增删清空、下拉/菜单/提示、进度条。
- 未包含虚拟机桌面、本机路径或个人信息；离屏渲染不替代屏幕像素验收。
