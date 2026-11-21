# 风格研究预览与选择

日期：2026-11-21。使用生产 `MainWindow` / `SettingsPanel` 离屏渲染。

## 调色 A/B

- 纯中性灰：`final/ab/palette-neutral-main-{light,dark}-{1x,2x}.png`、
  `final/ab/palette-neutral-settings-{light,dark}-{1x,2x}.png`
- 微暖中性灰：`final/ab/palette-warm-...`
- **选择微暖中性灰**。理由：参考截图里浅色并非纯灰，而是一层很轻的暖褐；
  换成纯中性后，白卡片与灰底的关系更“冷硬”，主窗口大面积灰底显得像工具面板。
  微暖只改变 1–4 个 sRGB 级，不引入黄色/粉色；对比度脚本仍全部通过。

## 消息样式 A/B

- A（左头像 + 外框气泡）：`final/ab/message-A-{light,dark}-{1x,2x}.png`
- B（左小头像 + 无外框正文流）：`final/ab/message-B-...`
- **选择 B**。参考 Claude/Codex 的助手回答是无框正文流，A 的外框/内框边会让
  长回答显得像嵌套卡片，且代码块自身已有卡片。B 保留正文流 + 独立代码卡片，
  用户消息仍是右对齐反色气泡。

## 自评（对照参考）

最差距的 5 点与修正：
1. 之前页面内容贴左、留白少 → 消息列/设置列最大 760/720 并居中，页面外边距 32。
2. 之前卡片和控件边框过重 → `borderStrong` 降到约 1.5:1，卡片边更轻。
3. 之前输入区是普通横条 → 改大圆角 composer 卡片（多行输入 + 底部工具栏 +
   卡片内截图 + 卡片下提示），最大宽度与消息列一致。
4. 之前空会话只有一行文字 → 品牌 logo + 问候 + 3 个可点击示例芯片。
5. 之前助手气泡是外框卡片 → 无外框正文流 + 24px 头像；代码块有独立语言头/
   复制按钮，正文表格有边框和内边距。

剩余：真实屏幕字体渲染与输入法（IME）未在虚拟机验证；消息流/浮层的过渡
动画只有 120–150ms 的时长令牌和侧栏浮层实现，主题切换仍是即时切换。

## 字体

`Microsoft YaHei UI`、`Segoe UI Variable Text`、`Cascadia Mono` 在虚拟机均
存在；详见 `docs/STYLE_REFERENCE.md`。拉丁/数字优先 Segoe UI Variable Text，
中文回退 Microsoft YaHei UI，代码 Cascadia Mono → Consolas。

完整最终渲染与对比：`final/settings/`、`final/main/`、`final/gallery-*.png`、`final/compare-*.png`、`final/overview-*.png`。

## 最终全量

`suite-final3/SUMMARY.txt`：Python **387 项 0 失败 0 跳过**、桌宠自检
**98 PASS**、桥接自检 **81 PASS**、C# 构建 0，`RESULT=PASS`。
