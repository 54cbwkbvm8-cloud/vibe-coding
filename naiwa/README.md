# AskPane · 奶蛙融合版

Windows 桌面 AI 助手与桌宠的融合实验，让对话窗口、Python 工作进程和 C# 桌宠在同一桌面会话中协作。

**开发预览 · M4.1（0.2.4）**：Windows 桌面 AI 助手与桌宠。此次预览聚焦会话、凭据与只读附件。核心验收已通过，外观导航误切仍在 M5 排查，不是正式稳定版。

[下载与历史版本](https://github.com/54cbwkbvm8-cloud/vibe-coding/releases) · [开发时间线](DEVELOPMENT_HISTORY.md) · [路线图](ROADMAP.md) · [更新日志](CHANGELOG.md)

## 当前能体验什么

| 模块 | 进度 |
| --- | --- |
| 桌面窗口 | Tauri/React 壳提供窗口显隐、紧凑模式、托盘和快捷键；Windows 虚拟机有实际原生验证 |
| 对话界面 | 支持受限 Markdown、代码高亮、公式和表格；浅色、深色、跟随系统与减少动画 |
| Python 桥接 | PySide6 与冻结 Python 服务共用 DeepSeek Provider；Tauri 支持流式回复、取消及失败后恢复，默认不保存；可手动启用 SQLite 本机历史（未加密） |
| 会话与附件 | 支持搜索、重命名、编辑及重新生成；由用户确认后才把已解析附件内容送往模型，原文件只读。图片现仅提供文件描述 |
| C# 桌宠 | 经命名管道接入原桌宠基线，验证身份握手、显隐、重连及退出 |
| 原版助手 | Python 3.11 / PySide6 的 Windows 全局助手另有 [v1.0.0 源码归档](https://github.com/54cbwkbvm8-cloud/vibe-coding/releases/tag/v1.0.0) |

## 本地开发

先查看 [现代桌面工程说明](desktop/naiwa/README.md) 和 [架构](docs/ARCHITECTURE.md)。从本目录运行最小的前端验证：

```sh
cd desktop/naiwa
npm ci --ignore-scripts
npm run check
npm run lint
npm test
npm run build
```

前端可在 macOS 验证；它不等于 Mac 原生应用。Windows 原生打包需要 Rust/MSVC、Windows SDK、WebView2 及对应的 Python/C# 组件。部分上游大素材不进 Git，须按 [供应链说明](docs/SUPPLY_CHAIN.md) 取回并验哈希；不要把普通源码 ZIP 当安装包。

## 源码布局

| 路径 | 职责 |
| --- | --- |
| [app](app/) | Python/PySide6 旧版助手、依赖及测试 |
| [pet-src](pet-src/) | C# 桌宠上游基线与桥接改动 |
| [desktop/naiwa](desktop/naiwa/) | Tauri / Rust / React / TypeScript 现代窗口 |
| [protocol](protocol/) | 本地桥接协议与样例 |
| [prototypes](prototypes/) | M0 技术验证原型 |
| [tools](tools/) · [docs](docs/) | 测试、构建工具、设计及验收文档 |

## 质量与边界

Windows 11 ARM64 虚拟机以 x64 仿真、200% 缩放验证：托盘恢复 10/10，持续交互 30 分 7.676 秒、77 轮。使用本地模拟 HTTP，未实测付费 API、物理 x64 或混合 DPI。运行尾部出现未解释的页面和主题变化，详见 [M4.1 验收报告](docs/baseline/migration/m4.1/REPORT.md)。

GitHub 只保存经过审核的副本；未发布的原始截图、录像、测试日志和本机脚本保留在本地。旧历史中的机器路径可能已脱敏，这些历史探针不能直接当通用脚本使用。

## 许可证

原版助手遵循其 [MIT License](app/LICENSE)，桌宠遵循其 [MIT License](pet-src/LICENSE)。品牌图片另有[版权说明](app/assets/brand/COPYRIGHT.md)，随依赖及第三方材料以[各自声明](app/THIRD_PARTY_NOTICES.md)为准。本次不为融合仓库新增或变更许可。
