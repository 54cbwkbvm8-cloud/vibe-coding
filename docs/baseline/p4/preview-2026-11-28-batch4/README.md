# 奶蛙预览 · 2026-11-28 · 第 4 批

| 图组 | 内容 |
| --- | --- |
| `浏览器/browser-{light,dark}-{1,2}x.png` | 独立官网浏览器壳、导航、品牌和聆听提示。页面内容为合成场景 |
| `弹窗/{light,dark}-{1,2}x/tray.png` | Windows Qt 托盘菜单 |
| `弹窗/{light,dark}-{1,2}x/dialog-{info,warning,error}.png` | 信息、切换确认与错误状态 |
| `弹窗/{light,dark}-{1,2}x/dialog-scrim.png` | 已显示的遮罩与对话框，按合成父窗叠放 |

在 Windows 11 用户会话中使用 Qt 1×/2× 渲染，系统 DPI 为 200%。原生
任务栏操作在实际 200% 下通过。浏览器导航测试使用离线合成页面，官网账号、
实际网页布局和音频录制未验证。聆听字样由测试直接触发 UI 状态。

本批修复了聆听提示在窄工具栏异常折行、2× 菜单图标被放大两次的问题。
托盘验证了通知区域图标弹出以及点击退出菜单项的信号。
对话框通过 Enter 默认按钮、Esc 取消和遮罩生命周期验证。

## 验证记录

- Windows Python 全量 523 项，0 失败、0 跳过，耗时 296.773 秒。
- PyInstaller 在 Windows 生成官网组件 `p4-1`，PE Machine `0x8664`，
  中文目录安装、清单与文件哈希验证、通过标准输出报告自检成功，旧登录
  启动参数被拒绝。未用真实官网账号。
- 清单 SHA-256 为
  `aa316354447e5275ff20b103d25e943ce73b2ff7fd7922b78882b159ff5b26e2`。
- 证据脚本 `tools/vm/render_browser_shell.py`、`tools/vm/render_app_popups.py`。
  本批代码提交 `4027ef6`、`1576c66`、`b4f5578`。
