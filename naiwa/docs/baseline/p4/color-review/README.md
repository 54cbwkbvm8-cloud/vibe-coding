# 柔和控件配色与头像证据

日期：2026-11-21。预览：`wide-empty-light.png`、`wide-sessions-light.png`、
`settings-wide-appearance-{light,dark}.png`。

## 令牌

| 状态 | 浅色 | 深色 |
| --- | --- | --- |
| control | `#ECE6DE` | `#282522` |
| controlHover | `#E2DBD2` | `#302D29` |
| controlPressed | `#D5CDC3` | `#3A3631` |
| controlDisabled | `#F3EFE9` | `#1E1C1A` |
| controlBorder | `#C9C3BA` | `#575149` |
| controlBorderHover | `#B3AA9E` | `#6B645B` |
| accent（炭灰） | `#3A342E` | `#E3DCD1` |
| accentText | `#F7F4EF` | `#171512` |
| focus（柔和环） | `#8A7D6E` | `#B8AC9C` |

测试强制：control/surface ≥1.15、controlBorder/control ≥1.3、
text/control ≥4.5、accentText/accent ≥7、focus/surface 与 focus/control ≥3。

## 已做

- `AnimatedButton` 自绘：hover/press/focus 补间，按下 0.98 内陷；默认灰、主按钮/
  选中炭灰；禁用与按下明显区分；设置页按钮全部换用。
- 保存后按钮“已保存 ✓”1.2s 并显示底栏状态；置顶提示写出状态。
- 侧栏清空按钮 24px 高；人设/设置图标垂直居中；会话/设置导航选中块同宽。
- 头像：AI 消息/空状态/状态卡改用品牌 logo；用户头像改线性人物。
- `file_attachments.py` + 55 项测试：只读解析、ZIP 防护、敏感文件、提示词隔离。

## 未做

- 状态矩阵图只覆盖次要/主要按钮、导航、会话行、芯片、Composer、输入框、
  开关、分段、下拉的**主要状态**，没有生成 6 状态 × 10 控件的完整矩阵。
- QSS 标准输入框/下拉/标签仍是即时状态，没有 AnimatedInput 自绘补间。
- 头像自定义（“我的头像”“奶蛙头像”选择/裁剪/恢复）未接入。
- 附件 UI、同意门、异步子进程、芯片、拖放/粘贴、消息气泡摘要、设置“文件”组
  未接入；解析模块目前只是独立服务。
- 附件解析不是子进程，超时/内存硬上限未接入。
