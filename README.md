# 奶蛙的荣光 × 奶蛙桌宠

Windows 桌面 AI 助手与桌宠的融合实验，让对话窗口、Python 工作进程和 C# 桌宠在同一桌面会话中协作。

**开发预览 · M1.2（0.2.2）**：核心验收已通过，尚待用户审核封板。不是稳定版；不要据此推定支持全部平台或生产场景。

[下载与历史版本](https://github.com/54cbwkbvm8-cloud/vibecoding/releases) · [开发时间线](DEVELOPMENT_HISTORY.md) · [路线图](ROADMAP.md) · [更新日志](CHANGELOG.md)

## 当前能体验什么

| 模块 | 进度 |
| --- | --- |
| 桌面窗口 | Tauri/React 壳提供窗口显隐、紧凑模式、托盘和快捷键；Windows 虚拟机有实际原生验证 |
| Python 桥接 | 本地合成流通过冻结工作进程返回界面；业务整体迁移不在 M1.2 范围 |
| C# 桌宠 | 经命名管道接入原桌宠基线，验证身份握手、显隐、重连及退出 |
| 原版助手 | Python 3.11 / PySide6 的 Windows 全局助手另有 [v1.0.0 源码归档](https://github.com/54cbwkbvm8-cloud/vibecoding/releases/tag/naiwa-assistant/v1.0.0) |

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

原项目的 Windows x64 候选包在虚拟机中验证了窗口专项、A/B/C 退出和持续交互，详见 [M1.2 报告](docs/baseline/migration/m1.2/REPORT.md)。此次迁移只复测前端和源码静态检查，没有重新启动 Windows 或构建安装包。真实多 DPI、物理 x64、输入法、麦克风、付费 API、跨 Windows 用户 ACL 与部分 GPU 证据仍需补验。

GitHub 只保存经过审核的副本；未发布的原始截图、录像、测试日志和本机脚本保留在本地。旧历史中的机器路径可能已脱敏，这些历史探针不能直接当通用脚本使用。

## 许可证

原版助手遵循其 [MIT License](app/LICENSE)，桌宠遵循其 [MIT License](pet-src/LICENSE)。品牌图片另有[版权说明](app/assets/brand/COPYRIGHT.md)，随依赖及第三方材料以[各自声明](app/THIRD_PARTY_NOTICES.md)为准。本次不为融合仓库新增或变更许可。
