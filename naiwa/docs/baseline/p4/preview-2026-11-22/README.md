# 奶蛙预览包 · 2026-11-22

这是本轮前四步（配色、头像、附件、主要动画）的视觉成果。默认控件强度为
**更轻**，在 `01-配色三档-*.png` 的第二列已标出“更轻 · 默认”。

## 文件名对照

| 包内文件 | 仓库来源 |
| --- | --- |
| `01-配色三档-light.png` / `dark.png` | `docs/baseline/p4/color-review-v2/1x/compare-main-settings-{light,dark}.png`（左侧加了默认标记） |
| `02-Composer五态-*.png` | `.../1x/compare-composer-{light,dark}.png` |
| `03-状态矩阵-*.png` | `.../1x/matrix-gengqing-{light,dark}@1x.png` |
| `03-状态矩阵-*-200%.png` | `.../2x/matrix-gengqing-{light,dark}@2x.png` |
| `04-头像对比-*.png` | `docs/baseline/p4/avatars/avatars-3x-{light,dark}.png` |
| `05-头像设置页-浅色.png` | `docs/baseline/p4/avatars/settings-avatars-light.png` |
| `06-附件界面-*.png` | `docs/baseline/p4/attachments/attachments-{light,dark}.png` |
| `07-主窗口-*.png` | `.../1x/main-gengqing-{light,dark}.png` |
| `08-设置外观-*.png` | `.../1x/settings-gengqing-{light,dark}.png` |
| `gifs/*.gif` | `docs/baseline/p4/motion/` 与 `motion/extra/` |

## 说明

- 全部为生产控件离屏渲染；1x/2x 对应 100%/200%，头像另含 300%。
- 三档完整令牌保留，设置 → 外观 → 控件强度可即时切换。
- 附件界面里的文件是测试生成的假文件；未使用真实个人文件。
- 未包含虚拟机桌面、本机路径或个人信息。
- 离屏渲染与真实屏幕可能有 1–2 px 差异，不作为屏幕像素验收。
- 未完成项：窗口 0.98 缩放、紧凑/侧栏宽度、会话增删/清空、截图缩略图、
  下拉/菜单/工具提示、滑块/进度/状态呼吸、C# 气泡高度与状态叠加层。
