# 开发与发布约定

- 功能、修复和文档分支分别用 `feat/`、`fix/`、`docs/`。提交描述实际变化，例如 `docs(migration): record native tray evidence`。每次提交聚焦一个可验证的改动。
- 界面改动运行 `npm run check`、`npm run lint`、`npm test`、`npm run build`。触及窗口、桥接或退出时，在专用 Windows 测试会话额外验证，无真实用户或付费服务参与的用例优先。
- Release 保留原阶段编号；融合版用 `naiwa-fusion/` 命名空间，桌宠用 `naiwa-pet/`。未封板的版本使用 Pre-release，不覆盖既有标签或改变其他项目的 Latest。
- 发布说明写清实际变化、原开发日期、验收范围、待验证项和来源提交。附件建议 `Naiwa-<version>-windows-x64-preview.zip`，附 SHA-256。
- 发布构建须人工核对源码对应关系、依赖再分发条款、包内许可证、配置及隐私。此仓库不自动发布：原生验收依赖专用 Windows 环境，不能用前端构建代替。
